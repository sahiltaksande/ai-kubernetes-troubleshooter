from collections.abc import Iterable
from pathlib import Path

import yaml

from agents.mcp_client import ALLOWED_TOOLS

from rag.configuration.registry_settings import (
    APPROVED_EXTERNAL_ALERTS,
    PROMETHEUS_RULES_PATH,
)

from rag.schemas import RunbookDocument


class RegistryValidationError(ValueError):
    pass


def load_custom_alert_names(
    path: Path = PROMETHEUS_RULES_PATH,
) -> frozenset[str]:

    try:

        with path.open(
            "r",
            encoding="utf-8-sig",
        ) as file:

            manifests = list(
                yaml.safe_load_all(file)
            )

    except (OSError, yaml.YAMLError) as exc:

        raise RegistryValidationError(
            "Unable to load Prometheus alert registry."
        ) from exc

    alert_names = set()

    for manifest in manifests:

        if manifest is None:
            continue

        if not isinstance(manifest, dict):
            raise RegistryValidationError(
                "Invalid Prometheus manifest."
            )

        if manifest.get("kind") != "PrometheusRule":
            continue

        spec = manifest.get("spec")

        if not isinstance(spec, dict):
            raise RegistryValidationError(
                "Invalid PrometheusRule spec."
            )

        groups = spec.get("groups")

        if not isinstance(groups, list):
            raise RegistryValidationError(
                "Invalid PrometheusRule groups."
            )

        for group in groups:

            if not isinstance(group, dict):
                raise RegistryValidationError(
                    "Invalid PrometheusRule group."
                )

            rules = group.get("rules")

            if not isinstance(rules, list):
                raise RegistryValidationError(
                    "Invalid PrometheusRule rules."
                )

            for rule in rules:

                if not isinstance(rule, dict):
                    raise RegistryValidationError(
                        "Invalid Prometheus rule."
                    )

                if "alert" not in rule:
                    continue

                name = rule["alert"]

                if (
                    not isinstance(name, str)
                    or not name.strip()
                    or name != name.strip()
                ):
                    raise RegistryValidationError(
                        "Invalid alert name."
                    )

                alert_names.add(name)

    if not alert_names:
        raise RegistryValidationError(
            "No custom Prometheus alerts found."
        )

    return frozenset(alert_names)


def validate_document_references(
    documents: Iterable[RunbookDocument],
    *,
    allowed_tools: frozenset[str],
    allowed_alerts: frozenset[str],
) -> None:

    errors = []

    for document in documents:

        metadata = document.metadata

        unknown_tools = (
            set(metadata.diagnostic_tools)
            - allowed_tools
        )

        unknown_alerts = (
            set(metadata.related_alerts)
            - allowed_alerts
        )

        if unknown_tools:

            errors.append(
                f"{metadata.id}: unknown MCP tools: "
                + ", ".join(sorted(unknown_tools))
            )

        if unknown_alerts:

            errors.append(
                f"{metadata.id}: unknown alerts: "
                + ", ".join(sorted(unknown_alerts))
            )

    if errors:

        raise RegistryValidationError(
            "Runbook registry validation failed:\n"
            + "\n".join(errors)
        )


def validate_knowledge_base_registries(
    documents: Iterable[RunbookDocument],
    *,
    rules_path: Path = PROMETHEUS_RULES_PATH,
) -> dict:

    documents = list(documents)

    if not documents:
        raise RegistryValidationError(
            "No documents supplied for validation."
        )

    custom_alerts = load_custom_alert_names(
        rules_path
    )

    allowed_alerts = (
        custom_alerts | APPROVED_EXTERNAL_ALERTS
    )

    validate_document_references(
        documents,
        allowed_tools=ALLOWED_TOOLS,
        allowed_alerts=allowed_alerts,
    )

    referenced_tools = {
        tool
        for document in documents
        for tool in document.metadata.diagnostic_tools
    }

    referenced_alerts = {
        alert
        for document in documents
        for alert in document.metadata.related_alerts
    }

    return {
        "status": "passed",
        "validated_documents": len(documents),
        "authorized_mcp_tools": len(ALLOWED_TOOLS),
        "referenced_mcp_tools": len(referenced_tools),
        "custom_alerts": len(custom_alerts),
        "approved_external_alerts": len(
            APPROVED_EXTERNAL_ALERTS
        ),
        "referenced_alerts": len(referenced_alerts),
        "unused_mcp_tools": sorted(
            ALLOWED_TOOLS - referenced_tools
        ),
        "unused_alerts": sorted(
            allowed_alerts - referenced_alerts
        ),
    }
