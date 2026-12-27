import asyncio
import json
import time

from google.genai import types

from agents.budget import InvestigationBudget, BudgetExceeded
from agents.mcp_client import MCPClient
from agents.prompts import SRE_SYSTEM_PROMPT
from agents.providers.gemini import GeminiProvider
from agents.configuration.gemini_settings import gemini_settings


class SREAgent:

    def __init__(self):
        self.provider = GeminiProvider()

    @staticmethod
    def build_tools(mcp: MCPClient):

        declarations = [
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters_json_schema=tool["input_schema"]
            )
            for tool in mcp.tools.values()
        ]

        return [
            types.Tool(
                function_declarations=declarations
            )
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
                        types.FunctionCallingConfig(
                            mode="AUTO"
                        )
                    )
                )
            )
        )

    @staticmethod
    def estimate_tokens(history, tools):

        payload = json.dumps(
            {
                "history": [
                    item.model_dump(mode="json")
                    for item in history
                ],
                "tools": [
                    tool.model_dump(mode="json")
                    for tool in tools
                ],
                "system": SRE_SYSTEM_PROMPT
            },
            ensure_ascii=False
        )

        # Approximate token estimate with safety margin.
        return (
            len(payload.encode("utf-8")) // 4
            + gemini_settings.max_tokens
            + 512
        )

    async def investigate(self, incident: str) -> dict:

        if not incident.strip():
            raise ValueError("Incident description cannot be empty.")

        if len(incident) > 4000:
            raise ValueError("Incident description is too large.")

        budget = InvestigationBudget()

        trace = []
        evidence = []
        seen_calls = set()

        report = None
        status = "incomplete"
        stop_reason = None

        history = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(text=incident)
                ]
            )
        ]

        try:

            async with asyncio.timeout(
                budget.limits.max_duration_seconds
            ):

                async with MCPClient.connect() as mcp:

                    tools = self.build_tools(mcp)

                    while True:

                        final_only = (
                            budget.llm_requests
                            >= budget.limits.max_llm_requests - 1
                            or budget.tool_calls
                            >= budget.limits.max_tool_calls
                        )

                        remaining = (
                            budget.limits.max_total_tokens
                            - budget.total_tokens
                        )

                        investigation_estimate = (
                            self.estimate_tokens(history, tools)
                        )

                        final_estimate = (
                            self.estimate_tokens(history, [])
                        )

                        if evidence and (
                            investigation_estimate
                            + final_estimate > remaining
                        ):
                            final_only = True

                        estimated = (
                            final_estimate
                            if final_only
                            else investigation_estimate
                        )

                        if final_only:
                            trace.append({
                                "type": "finalization",
                                "reason": "Investigation limit or budget reserve"
                            })

                        trace.append({
                            "type": "budget_check",
                            "estimated_tokens": estimated,
                            "remaining_tokens": max(
                                0,
                                budget.limits.max_total_tokens
                                - budget.total_tokens
                            )
                        })

                        budget.reserve_llm_request(estimated)

                        started = time.perf_counter()

                        response = await (
                            self.provider.client.aio.models
                            .generate_content(
                                model=gemini_settings.model_id,
                                contents=history,
                                config=self.build_config(
                                    tools,
                                    final_only
                                )
                            )
                        )

                        usage = response.usage_metadata

                        trace.append({
                            "type": "llm",
                            "request": budget.llm_requests,
                            "latency_ms": round(
                                (time.perf_counter() - started)
                                * 1000, 2
                            ),
                            "total_tokens": (
                                usage.total_token_count
                                if usage else None
                            )
                        })

                        if not usage or usage.total_token_count is None:
                            raise RuntimeError(
                                "Token usage metadata unavailable."
                            )

                        budget.record_usage(
                            input_tokens=(
                                usage.prompt_token_count or 0
                            ),
                            output_tokens=(
                                usage.candidates_token_count or 0
                            ),
                            thinking_tokens=(
                                usage.thoughts_token_count or 0
                            ),
                            total_tokens=usage.total_token_count
                        )

                        calls = response.function_calls or []

                        if not calls:

                            report = response.text

                            if not report or not report.strip():
                                raise RuntimeError(
                                    "Agent returned an empty report."
                                )

                            finish = (
                                response.candidates[0].finish_reason
                                if response.candidates else None
                            )

                            stop_reason = getattr(
                                finish, "value", str(finish)
                            )

                            if stop_reason == "STOP" and evidence:
                                status = "completed"
                            else:
                                status = "incomplete"

                            break

                        if final_only:
                            raise RuntimeError(
                                "Unexpected tool call during finalization."
                            )

                        history.append(
                            response.candidates[0].content
                        )

                        response_parts = []

                        for call in calls:

                            name = call.name
                            arguments = dict(call.args or {})

                            signature = json.dumps(
                                [name, arguments],
                                sort_keys=True
                            )

                            if name not in mcp.tools:

                                result = {
                                    "success": False,
                                    "error": "Unauthorized tool."
                                }

                            elif signature in seen_calls:

                                result = {
                                    "success": False,
                                    "error": "Duplicate tool call."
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

                                result = await mcp.call_tool(
                                    name,
                                    arguments
                                )

                                trace.append({
                                    "type": "tool",
                                    "name": name,
                                    "success": result["success"],
                                    "latency_ms": result["latency_ms"]
                                })

                                if result["success"]:

                                    evidence.append({
                                        "id": f"E{len(evidence) + 1}",
                                        "tool": name
                                    })

                                    result["evidence_id"] = (
                                        evidence[-1]["id"]
                                    )

                            response_parts.append(
                                types.Part.from_function_response(
                                    name=name,
                                    response=result
                                )
                            )

                        history.append(
                            types.Content(
                                role="user",
                                parts=response_parts
                            )
                        )

        except BudgetExceeded as error:

            status = "budget_exhausted"
            stop_reason = str(error)

        except TimeoutError:

            status = "timeout"
            stop_reason = "Investigation duration exceeded."

        except Exception as error:

            status = "failed"

            def inspect_exception(exc):

                details = {
                    "type": type(exc).__name__,
                    "code": (
                        getattr(exc, "code", None)
                        if isinstance(
                            getattr(exc, "code", None), int
                        )
                        else None
                    )
                }

                if isinstance(exc, BudgetExceeded):
                    details["reason"] = str(exc)

                if isinstance(exc, BaseExceptionGroup):
                    details["nested"] = [
                        inspect_exception(child)
                        for child in exc.exceptions
                    ]

                return details

            trace.append({
                "type": "exception_details",
                "details": inspect_exception(error)
            })

            def exception_leaves(exc):
                if isinstance(exc, BaseExceptionGroup):
                    return [
                        leaf
                        for child in exc.exceptions
                        for leaf in exception_leaves(child)
                    ]
                return [exc]

            leaves = exception_leaves(error)

            if leaves and all(
                isinstance(leaf, BudgetExceeded)
                for leaf in leaves
            ):
                status = "budget_exhausted"

            error_type = type(error).__name__
            error_code = getattr(error, "code", None)

            stop_reason = (
                str(leaves[0])
                if status == "budget_exhausted"
                else "Investigation execution failed."
            )

            trace.append({
                "type": "error",
                "error_type": error_type,
                "error_code": (
                    error_code
                    if isinstance(error_code, int)
                    else None
                ),
                "llm_requests": budget.llm_requests,
                "tool_calls": budget.tool_calls
            })

        return {
            "provider": "gemini",
            "model": gemini_settings.model_id,
            "status": status,
            "stop_reason": stop_reason,
            "report": report,
            "evidence": evidence,
            "metrics": budget.summary(),
            "trace": trace
        }
