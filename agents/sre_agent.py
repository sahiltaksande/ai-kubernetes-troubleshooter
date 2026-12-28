import asyncio
import json
import time

from google.genai import types
from pydantic import ValidationError

from agents.budget import InvestigationBudget, BudgetExceeded
from agents.costing.usage import normalize_gemini_usage
from agents.costing.investigation_cost import summarize_investigation_cost
from agents.mcp_client import MCPClient, ALLOWED_TOOLS
from agents.tool_selector import select_tools
from agents.tool_expansion import (
    expand_from_response,
    expand_to_full,
)
from agents.prompts import SRE_SYSTEM_PROMPT
from agents.providers.gemini import GeminiProvider
from agents.configuration.gemini_settings import gemini_settings
from agents.evidence import EvidenceRegistry, EvidenceLimitExceeded
from agents.evidence_optimizer import project_tool_response
from agents.context_accounting import (
    measure_investigation_context,
    measure_report_context,
)
from agents.report_generator import ReportGenerator, REPORT_SYSTEM_PROMPT
from agents.report_validator import ReportValidationError
from agents.schema_adapter import build_gemini_report_schema
from agents.provider_errors import classify_provider_error
from agents.rag_service import (
    AgentRAGService,
    RAGUnavailableError
)
from agents.rag_metrics import summarize_rag
from agents.investigation_prompt import build_investigation_prompt

from agents.observability.trace_context import extract_trace_id

from agents.observability.instrumentation import (
    safe_span,
    record_investigation_result,
    llm_span,
    record_llm_response,
    mark_success,
    mcp_span,
    record_mcp_result,
    record_rag_result,
)



class SREAgent:

    def __init__(self, *, rag_service=None):
        self.provider = GeminiProvider()
        self.report_generator = ReportGenerator(self.provider)

        self.rag_service = (
            rag_service
            if rag_service is not None
            else AgentRAGService()
        )

    @staticmethod
    def build_tools(
        mcp: MCPClient,
        selected_tools=None,
    ):

        selected = (
            set(mcp.tools)
            if selected_tools is None
            else set(selected_tools)
        )

        selected.intersection_update(ALLOWED_TOOLS)

        declarations = [
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters_json_schema=tool["input_schema"]
            )
            for name, tool in mcp.tools.items()
            if name in selected
        ]

        return [
            types.Tool(function_declarations=declarations)
        ]

    @staticmethod
    def build_config(tools, final_only=False):

        return types.GenerateContentConfig(
            system_instruction=SRE_SYSTEM_PROMPT,
            tools=None if final_only else tools,
            temperature=gemini_settings.temperature,
            max_output_tokens=gemini_settings.max_tokens,
            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True
                )
            ),
            tool_config=(
                None if final_only else types.ToolConfig(
                    function_calling_config=(
                        types.FunctionCallingConfig(mode="AUTO")
                    )
                )
            )
        )

    @staticmethod
    def measure_context(history, tools):

        return measure_investigation_context(
            history,
            tools,
            SRE_SYSTEM_PROMPT,
            max_output_tokens=gemini_settings.max_tokens,
        )

    @staticmethod
    def estimate_tokens(history, tools):

        return SREAgent.measure_context(
            history,
            tools,
        )["estimated_total_tokens"]

    def measure_report_context(
        self,
        incident,
        evidence,
        notes,
        *,
        runbook_context=None
    ):

        return measure_report_context(
            self.report_generator.build_prompt(
                incident,
                evidence,
                notes,
                runbook_context=runbook_context,
            ),
            REPORT_SYSTEM_PROMPT,
            build_gemini_report_schema(),
            max_output_tokens=gemini_settings.max_tokens,
        )

    def estimate_report_tokens(
        self,
        incident,
        evidence,
        notes,
        *,
        runbook_context=None
    ):

        return self.measure_report_context(
            incident,
            evidence,
            notes,
            runbook_context=runbook_context,
        )["estimated_total_tokens"]

    @staticmethod
    def record_response(
        response,
        budget,
        trace,
        started,
        stage
    ):

        usage = response.usage_metadata

        trace.append({
            "type": "llm",
            "stage": stage,
            "request": budget.llm_requests,
            "latency_ms": round(
                (time.perf_counter() - started) * 1000,
                2
            ),
            "total_tokens": (
                usage.total_token_count if usage else None
            )
        })

        if not usage or usage.total_token_count is None:
            raise RuntimeError(
                "Token usage metadata unavailable."
            )

        normalized_usage = normalize_gemini_usage(
            usage
        )

        budget.record_usage(
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=usage.candidates_token_count or 0,
            thinking_tokens=usage.thoughts_token_count or 0,
            total_tokens=usage.total_token_count,
            usage_complete=normalized_usage is not None
        )

    @staticmethod
    def finish_reason(response):

        finish = (
            response.candidates[0].finish_reason
            if response.candidates else None
        )

        return getattr(finish, "value", str(finish))

    @staticmethod
    def exception_leaves(error):

        if isinstance(error, BaseExceptionGroup):
            return [
                leaf
                for child in error.exceptions
                for leaf in SREAgent.exception_leaves(child)
            ]

        return [error]

    @staticmethod
    def inspect_exception(error):

        code = getattr(error, "code", None)

        details = {
            "type": type(error).__name__,
            "code": code if isinstance(code, int) else None
        }

        if isinstance(error, ReportValidationError):
            details["validation_codes"] = list(error.codes)

        if isinstance(error, ValidationError):
            details["schema_error_count"] = error.error_count()

        if isinstance(error, BudgetExceeded):
            details["reason"] = str(error)

        if isinstance(error, BaseExceptionGroup):
            details["nested"] = [
                SREAgent.inspect_exception(child)
                for child in error.exceptions
            ]

        return details

    async def investigate(self, incident: str) -> dict:

        with safe_span("sre.investigation") as span:

            result = await self._investigate(incident)

            result["trace_id"] = extract_trace_id(span)

            record_investigation_result(
                span,
                result
            )

            return result

    async def _investigate(self, incident: str) -> dict:

        if not incident.strip():
            raise ValueError(
                "Incident description cannot be empty."
            )

        if len(incident) > 4000:
            raise ValueError(
                "Incident description is too large."
            )

        budget = InvestigationBudget()
        registry = EvidenceRegistry()

        trace = []
        seen_calls = set()
        limitations = []

        report = None
        status = "incomplete"
        stop_reason = None
        investigation_end = "Investigation not completed."

        rag_result = None
        runbook_context = None
        history = []

        try:

            async with asyncio.timeout(
                budget.limits.max_duration_seconds
            ):

                # Retrieve advisory knowledge once per investigation.
                with safe_span("rag.retrieve") as span:

                    rag_result = await self.rag_service.retrieve_async(
                        incident
                    )

                    record_rag_result(span, rag_result)

                trace.append({
                    "type": "rag_retrieval",
                    "status": rag_result.status,
                    "retrieval_requests": (
                        rag_result.retrieval_requests
                    ),
                    "latency_ms": rag_result.latency_ms,
                    "error_code": rag_result.error_code
                })

                limitations.extend(
                    rag_result.limitations
                )

                self.rag_service.enforce_failure_policy(
                    rag_result
                )

                if rag_result.status in (
                    "completed", "partial"
                ):

                    runbook_context = rag_result.context

                history = [
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_text(
                                text=build_investigation_prompt(
                                    incident,
                                    rag_result
                                )
                            )
                        ]
                    )
                ]

                async with MCPClient.connect() as mcp:

                    selection = select_tools(
                        incident,
                        mcp.tools,
                        enabled=budget.limits.adaptive_tools_enabled,
                    )

                    trace.append({
                        "type": "tool_selection",
                        "stage": "initial",
                        **selection.to_dict(),
                    })

                    while True:

                        request_selection = selection

                        request_tool_names = frozenset(
                            request_selection.selected_tools
                        )

                        tools = self.build_tools(
                            mcp,
                            request_tool_names,
                        )

                        evidence = registry.records()

                        remaining = (
                            budget.limits.max_total_tokens
                            - budget.total_tokens
                        )

                        context_measurement = (
                            self.measure_context(history, tools)
                        )

                        investigation_estimate = (
                            context_measurement["estimated_total_tokens"]
                        )

                        report_context_measurement = (
                            self.measure_report_context(
                                incident,
                                evidence,
                                "\n".join(limitations),
                                runbook_context=runbook_context
                            )
                        )

                        report_estimate = (
                            report_context_measurement[
                                "estimated_total_tokens"
                            ]
                        )

                        final_only = (
                            budget.llm_requests
                            >= budget.limits.max_llm_requests - 1
                            or budget.tool_calls
                            >= budget.limits.max_tool_calls
                            or investigation_estimate
                            + report_estimate > remaining
                        )

                        if final_only:

                            investigation_end = (
                                "Investigation stopped to preserve "
                                "the final report budget."
                            )

                            limitations.append(investigation_end)

                            break

                        trace.append({
                            "type": "budget_check",
                            "stage": "investigation",
                            "tool_selection": (
                                request_selection.to_dict()
                            ),
                            "context_accounting": (
                                context_measurement
                            ),
                            "estimated_tokens": (
                                investigation_estimate
                            ),
                            "estimated_report_tokens": (
                                report_estimate
                            ),
                            "reserved_report_context": (
                                report_context_measurement
                            ),
                            "remaining_tokens": remaining
                        })

                        budget.reserve_llm_request(
                            investigation_estimate
                        )

                        with llm_span(
                            "investigation",
                            gemini_settings.model_id,
                            budget.llm_requests
                        ) as span:

                            started = time.perf_counter()

                            response = await (
                                self.provider.client.aio.models
                                .generate_content(
                                    model=gemini_settings.model_id,
                                    contents=history,
                                    config=self.build_config(tools)
                                )
                            )

                            record_llm_response(span, response)

                            self.record_response(
                                response,
                                budget,
                                trace,
                                started,
                                "investigation"
                            )

                            mark_success(span)

                        calls = response.function_calls or []

                        if not calls:

                            finish = self.finish_reason(response)

                            investigation_end = (
                                "Model ended diagnostic investigation."
                            )

                            if (
                                finish == "STOP"
                                and not evidence
                                and selection.profile != "full"
                            ):

                                selection = expand_to_full(
                                    selection,
                                    mcp.tools,
                                    reason="no_evidence_fallback",
                                )

                                trace.append({
                                    "type": "tool_selection",
                                    "stage": "expansion",
                                    **selection.to_dict(),
                                })

                                history.append(
                                    response.candidates[0].content
                                )

                                history.append(
                                    types.Content(
                                        role="user",
                                        parts=[
                                            types.Part.from_text(
                                                text=(
                                                    "No diagnostic evidence "
                                                    "has been collected. "
                                                    "Additional authorized "
                                                    "tools are now available. "
                                                    "Continue investigation "
                                                    "if useful evidence can "
                                                    "be obtained."
                                                )
                                            )
                                        ],
                                    )
                                )

                                continue

                            if finish != "STOP":

                                limitations.append(
                                    "Investigation response ended "
                                    "with a non-STOP finish reason."
                                )

                            break

                        history.append(
                            response.candidates[0].content
                        )

                        response_parts = []
                        evidence_limit_reached = False

                        for call in calls:

                            name = call.name
                            raw_arguments = call.args

                            arguments = (
                                {}
                                if raw_arguments is None
                                else raw_arguments
                            )

                            valid_arguments = isinstance(
                                arguments, dict
                            )

                            signature = None
                            hidden_tool_request = False

                            if valid_arguments:

                                try:

                                    signature = json.dumps(
                                        [name, arguments],
                                        sort_keys=True,
                                        allow_nan=False
                                    )

                                except (TypeError, ValueError):

                                    valid_arguments = False

                            if not valid_arguments:

                                result = {
                                    "success": False,
                                    "error": "Malformed tool arguments."
                                }

                            elif (
                                name not in ALLOWED_TOOLS
                                or name not in mcp.tools
                            ):

                                result = {
                                    "success": False,
                                    "error": "Unauthorized tool."
                                }

                            elif name not in request_tool_names:

                                hidden_tool_request = True

                                expanded = expand_to_full(
                                    selection,
                                    mcp.tools,
                                    reason="hidden_tool_requested",
                                )

                                if expanded != selection:

                                    selection = expanded

                                    trace.append({
                                        "type": "tool_selection",
                                        "stage": "expansion",
                                        **selection.to_dict(),
                                    })

                                result = {
                                    "success": False,
                                    "error": (
                                        "Tool was not exposed for this "
                                        "request. It may be requested "
                                        "in the next diagnostic turn."
                                    )
                                }

                            elif signature in seen_calls:

                                result = {
                                    "success": False,
                                    "error": "Duplicate tool call."
                                }

                            elif evidence_limit_reached:

                                result = {
                                    "success": False,
                                    "error": "Evidence limit reached."
                                }

                            elif (
                                budget.tool_calls
                                >= budget.limits.max_tool_calls
                            ):

                                result = {
                                    "success": False,
                                    "error": "Tool budget exhausted."
                                }

                            else:

                                budget.reserve_tool_call()
                                seen_calls.add(signature)

                                with mcp_span(
                                    name,
                                    budget.tool_calls
                                ) as span:

                                    result = await mcp.call_tool(
                                        name,
                                        arguments
                                    )

                                    telemetry_tool_result = {
                                        "success": result["success"],
                                        "latency_ms": result["latency_ms"],
                                    }

                                    trace.append({
                                        "type": "tool",
                                        "name": name,
                                        "success": result["success"],
                                        "latency_ms": result["latency_ms"]
                                    })

                                    if result["success"]:

                                        try:

                                            evidence_id = registry.add(
                                                name,
                                                arguments,
                                                result
                                            )

                                            result["evidence_id"] = (
                                                evidence_id
                                            )

                                        except EvidenceLimitExceeded:

                                            evidence_limit_reached = True

                                            result = {
                                                "success": False,
                                                "error": (
                                                    "Evidence storage "
                                                    "limit reached."
                                                )
                                            }

                                    if "evidence_id" in result:

                                        telemetry_tool_result["evidence_id"] = (
                                            result["evidence_id"]
                                        )

                                    record_mcp_result(
                                        span,
                                        telemetry_tool_result
                                    )

                                if not evidence_limit_reached:

                                    expanded = expand_from_response(
                                        selection,
                                        mcp.tools,
                                        name,
                                        result,
                                    )

                                    if expanded != selection:

                                        selection = expanded

                                        trace.append({
                                            "type": "tool_selection",
                                            "stage": "expansion",
                                            **selection.to_dict(),
                                        })

                            if (
                                not result["success"]
                                and not hidden_tool_request
                            ):

                                limitations.append(
                                    f"Diagnostic call {name} "
                                    "did not provide usable evidence."
                                )

                            projected_result = project_tool_response(
                                name,
                                result,
                            )

                            part = types.Part.from_function_response(
                                name=name,
                                response=projected_result
                            )

                            if getattr(call, "id", None):

                                part.function_response.id = call.id

                            response_parts.append(part)

                        history.append(
                            types.Content(
                                role="user",
                                parts=response_parts
                            )
                        )

                        if evidence_limit_reached:

                            investigation_end = (
                                "Evidence storage limit reached."
                            )

                            limitations.append(investigation_end)

                            break

                # Dedicated structured report generation.

                evidence = registry.records()

                if not evidence:

                    limitations.append(
                        "No successful diagnostic evidence collected."
                    )

                notes = "\n".join(
                    dict.fromkeys(
                        [investigation_end] + limitations
                    )
                )

                report_context_measurement = (
                    self.measure_report_context(
                        incident,
                        evidence,
                        notes,
                        runbook_context=runbook_context
                    )
                )

                estimated = report_context_measurement[
                    "estimated_total_tokens"
                ]

                trace.append({
                    "type": "finalization",
                    "reason": investigation_end,
                    "evidence_count": len(evidence)
                })

                trace.append({
                    "type": "budget_check",
                    "stage": "report_generation",
                    "context_accounting": (
                        report_context_measurement
                    ),
                    "estimated_tokens": estimated,
                    "remaining_tokens": max(
                        0,
                        budget.limits.max_total_tokens
                        - budget.total_tokens
                    )
                })

                budget.reserve_llm_request(estimated)

                with llm_span(
                    "report_generation",
                    gemini_settings.model_id,
                    budget.llm_requests
                ) as span:

                    started = time.perf_counter()

                    response = await self.report_generator.generate(
                        incident=incident,
                        evidence=evidence,
                        investigation_notes=notes,
                        runbook_context=runbook_context
                    )

                    record_llm_response(span, response)

                    self.record_response(
                        response,
                        budget,
                        trace,
                        started,
                        "report_generation"
                    )

                    mark_success(span)

                stop_reason = self.finish_reason(response)

                safe_finish_reason = (
                    stop_reason
                    if stop_reason in {
                        "STOP",
                        "MAX_TOKENS",
                        "SAFETY",
                        "RECITATION",
                        "OTHER",
                        "BLOCKLIST",
                        "PROHIBITED_CONTENT",
                        "SPII",
                        "MALFORMED_FUNCTION_CALL"
                    }
                    else "UNKNOWN"
                )

                trace.append({
                    "type": "report_generation_finish",
                    "finish_reason": safe_finish_reason
                })

                if stop_reason != "STOP":

                    raise ReportValidationError(
                        "Structured generation did not finish normally.",
                        codes=("REPORT_GENERATION_INCOMPLETE",)
                    )

                validated_report = (
                    self.report_generator.parse_response(
                        response.text,
                        evidence,
                        runbook_context=runbook_context
                    )
                )

                # Preserve system-observed limitations independently
                # of whether the model included them.

                validated_report.limitations = list(
                    dict.fromkeys(
                        validated_report.limitations + limitations
                    )
                )

                report = validated_report.model_dump(
                    mode="json"
                )

                trace.append({
                    "type": "report_validation",
                    "success": True
                })

                if (
                    evidence
                    and report["incident_status"] != "unknown"
                    and report["supporting_evidence"]
                    and not limitations
                ):
                    status = "completed"
                else:
                    status = "incomplete"

        except Exception as error:

            leaves = self.exception_leaves(error)

            trace.append({
                "type": "exception_details",
                "details": self.inspect_exception(error)
            })

            if leaves and all(
                isinstance(leaf, BudgetExceeded)
                for leaf in leaves
            ):

                status = "budget_exhausted"
                stop_reason = str(leaves[0])

            elif leaves and all(
                isinstance(leaf, RAGUnavailableError)
                for leaf in leaves
            ):

                status = "rag_unavailable"
                stop_reason = (
                    "Required runbook retrieval is unavailable."
                )

            elif leaves and all(
                isinstance(leaf, TimeoutError)
                for leaf in leaves
            ):

                status = "timeout"
                stop_reason = (
                    "Investigation duration exceeded."
                )

            elif leaves and all(
                isinstance(
                    leaf,
                    (ValidationError, ReportValidationError)
                )
                for leaf in leaves
            ):

                status = "validation_failed"
                stop_reason = (
                    "Structured incident report failed validation."
                )

                trace.append({
                    "type": "report_validation",
                    "success": False
                })

            else:

                classifications = [
                    classify_provider_error(leaf)
                    for leaf in leaves
                ]

                if (
                    classifications
                    and all(item is not None for item in classifications)
                    and all(
                        item == classifications[0]
                        for item in classifications
                    )
                ):

                    status, stop_reason = classifications[0]

                else:

                    status = "failed"
                    stop_reason = "Investigation execution failed."

            trace.append({
                "type": "error",
                "error_type": type(error).__name__,
                "llm_requests": budget.llm_requests,
                "tool_calls": budget.tool_calls
            })

        return {
            "provider": "gemini",
            "model": gemini_settings.model_id,
            "status": status,
            "stop_reason": stop_reason,
            "investigation_end": investigation_end,
            "report": report,
            "evidence": registry.records(),
            "evidence_summary": registry.summary(),
            "rag": (
                rag_result.model_dump(mode="json")
                if rag_result is not None
                else None
            ),
            "metrics": {
                **budget.summary(),
                "cost": summarize_investigation_cost(
                    budget,
                    provider="gemini",
                    model=gemini_settings.model_id
                ),
                "rag": summarize_rag(rag_result),
                "cited_runbook_references": (
                    len(report.get("runbook_references", []))
                    if report is not None
                    else None
                )
            },
            "trace": trace
        }
