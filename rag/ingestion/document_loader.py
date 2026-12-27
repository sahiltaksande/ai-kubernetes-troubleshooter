import hashlib
import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from rag.schemas import (
    RunbookDocument,
    RunbookMetadata,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_KNOWLEDGE_BASE = (
    PROJECT_ROOT / "knowledge-base"
)

MAX_DOCUMENT_BYTES = 128 * 1024

REQUIRED_SECTIONS = (
    "Overview",
    "Symptoms",
    "Possible Causes",
    "Diagnostic Procedure",
    "Root Cause Confirmation",
    "Remediation",
    "Recovery Verification",
    "Safety Constraints",
    "Escalation Criteria",
)

CATEGORY_DIRECTORIES = {
    "kubernetes": "runbooks/kubernetes",
    "observability": "runbooks/observability",
    "policy": "policies",
}


class DocumentLoadError(ValueError):
    pass


class UniqueKeyLoader(yaml.SafeLoader):
    pass


def construct_unique_mapping(loader, node):

    loader.flatten_mapping(node)

    mapping = {}

    for key_node, value_node in node.value:

        key = loader.construct_object(key_node)

        if not isinstance(key, str):
            raise DocumentLoadError(
                "Metadata keys must be strings."
            )

        if key in mapping:
            raise DocumentLoadError(
                "Duplicate YAML metadata key."
            )

        mapping[key] = loader.construct_object(
            value_node
        )

    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    construct_unique_mapping,
)


def parse_front_matter(
    text: str,
) -> tuple[dict, str]:

    lines = text.splitlines()

    if not lines or lines[0].strip() != "---":
        raise DocumentLoadError(
            "Missing YAML front matter."
        )

    closing_index = None

    for index in range(1, len(lines)):

        if lines[index].strip() == "---":
            closing_index = index
            break

    if closing_index is None:
        raise DocumentLoadError(
            "Unclosed YAML front matter."
        )

    metadata_text = "\n".join(
        lines[1:closing_index]
    )

    content = "\n".join(
        lines[closing_index + 1:]
    ).strip()

    try:

        # Runbook metadata does not require YAML aliases.
        for token in yaml.scan(metadata_text):

            if isinstance(
                token,
                (yaml.tokens.AnchorToken,
                 yaml.tokens.AliasToken),
            ):
                raise DocumentLoadError(
                    "YAML anchors and aliases are not allowed."
                )

        metadata = yaml.load(
            metadata_text,
            Loader=UniqueKeyLoader,
        )

    except yaml.YAMLError as exc:

        raise DocumentLoadError(
            "Invalid YAML metadata."
        ) from exc

    if not isinstance(metadata, dict):
        raise DocumentLoadError(
            "Runbook metadata must be a mapping."
        )

    if not content:
        raise DocumentLoadError(
            "Runbook content is empty."
        )

    return metadata, content


def validate_sections(content: str) -> None:

    headings = []

    for line in content.splitlines():

        match = re.match(
            r"^##\s+(.+?)\s*$",
            line,
        )

        if match:
            headings.append(match.group(1))

    missing = [
        section
        for section in REQUIRED_SECTIONS
        if section not in headings
    ]

    if missing:
        raise DocumentLoadError(
            "Missing required sections: "
            + ", ".join(missing)
        )

    if len(headings) != len(set(headings)):
        raise DocumentLoadError(
            "Duplicate section headings."
        )


def load_document(
    path: Path,
    root: Path,
) -> RunbookDocument:

    root = root.resolve()

    if path.is_symlink():
        raise DocumentLoadError(
            "Symbolic links are not allowed."
        )

    path = path.resolve()

    if not path.is_relative_to(root):
        raise DocumentLoadError(
            "Document is outside the knowledge base."
        )

    if path.suffix.lower() != ".md":
        raise DocumentLoadError(
            "Only Markdown documents are supported."
        )

    source = path.relative_to(root).as_posix()

    try:

        with path.open("rb") as file:

            raw = file.read(
                MAX_DOCUMENT_BYTES + 1
            )

        if len(raw) > MAX_DOCUMENT_BYTES:
            raise DocumentLoadError(
                "Document exceeds maximum size."
            )

        text = raw.decode("utf-8-sig")

    except (OSError, UnicodeError) as exc:

        raise DocumentLoadError(
            "Unable to read document."
        ) from exc

    try:

        metadata_data, content = (
            parse_front_matter(text)
        )

        metadata = RunbookMetadata.model_validate(
            metadata_data
        )

        expected_directory = (
            CATEGORY_DIRECTORIES[metadata.category]
        )

        if not source.startswith(
            expected_directory + "/"
        ):
            raise DocumentLoadError(
                "Document category does not match its directory."
            )

        validate_sections(content)

        content_hash = hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()

        return RunbookDocument(
            metadata=metadata,
            source=source,
            content=content,
            content_hash=content_hash,
        )

    except ValidationError as exc:

        raise DocumentLoadError(
            f"{source}: invalid document schema."
        ) from exc

    except DocumentLoadError as exc:

        raise DocumentLoadError(
            f"{source}: {exc}"
        ) from exc


def load_knowledge_base(
    root: Path = DEFAULT_KNOWLEDGE_BASE,
) -> list[RunbookDocument]:

    root = root.resolve()

    if not root.is_dir():
        raise DocumentLoadError(
            "Knowledge base directory does not exist."
        )

    documents = []
    seen_ids = set()

    paths = sorted(root.rglob("*.md"))

    for path in paths:

        if path == root / "README.md":
            continue

        document = load_document(path, root)

        runbook_id = document.metadata.id

        if runbook_id in seen_ids:
            raise DocumentLoadError(
                f"Duplicate runbook ID: {runbook_id}"
            )

        seen_ids.add(runbook_id)

        documents.append(document)

    if not documents:
        raise DocumentLoadError(
            "No runbooks found."
        )

    return sorted(
        documents,
        key=lambda document: document.metadata.id,
    )
