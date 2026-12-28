import asyncio

from contextlib import contextmanager

from opentelemetry.trace import Status, StatusCode

from agents.observability.telemetry import get_tracer

from agents.observability.metadata_policy import (
    is_allowed_attribute,
)



@contextmanager
def safe_span(name):

    manager = None

    try:

        tracer = get_tracer()

        manager = tracer.start_as_current_span(
            name,
            record_exception=False,
            set_status_on_exception=False,
        )

        span = manager.__enter__()

    except Exception:

        yield None
        return

    try:

        yield span

    except asyncio.CancelledError:

        mark_error(span, "cancelled")
        raise

    except BaseException:

        mark_error(span, "execution_failed")
        raise

    finally:

        try:

            manager.__exit__(None, None, None)

        except Exception:

            pass


def set_attributes(span, attributes):

    if span is None:
        return

    try:

        for key, value in attributes.items():

            if is_allowed_attribute(key, value):

                span.set_attribute(key, value)

    except Exception:

        pass


def mark_error(span, reason):

    if span is None:
        return

    try:

        span.set_status(
            Status(StatusCode.ERROR)
        )

        set_attributes(span, {
            "sre.error.category": (
                reason
                if is_allowed_attribute(
                    "sre.error.category", reason
                )
                else "unknown"
            ),
        })

    except Exception:

        pass


def mark_success(span):

    if span is None:
        return

    try:

        span.set_status(
            Status(StatusCode.OK)
        )

    except Exception:

        pass


def record_investigation_result(span, result):

    if span is None:
        return

    try:

        metrics = result.get("metrics", {})
        rag = metrics.get("rag", {})
        evidence = result.get("evidence", [])
        status = result.get("status", "unknown")

        attributes = {
            "sre.investigation.status": status,
            "sre.investigation.provider": result.get("provider"),
            "sre.investigation.model": result.get("model"),
            "sre.investigation.llm_requests":
                metrics.get("llm_requests"),
            "sre.investigation.tool_calls":
                metrics.get("tool_calls"),
            "sre.investigation.input_tokens":
                metrics.get("input_tokens"),
            "sre.investigation.output_tokens":
                metrics.get("output_tokens"),
            "sre.investigation.thinking_tokens":
                metrics.get("thinking_tokens"),
            "sre.investigation.total_tokens":
                metrics.get("total_tokens"),
            "sre.investigation.duration_seconds":
                metrics.get("elapsed_seconds"),
            "sre.investigation.remaining_tokens":
                metrics.get("remaining_tokens"),
            "sre.investigation.evidence_count":
                len(evidence),
            "sre.investigation.report_available":
                result.get("report") is not None,
            "sre.rag.status":
                rag.get("status"),
            "sre.rag.retrieval_requests":
                rag.get("retrieval_requests"),
            "sre.rag.cited_references":
                metrics.get("cited_runbook_references"),
        }

        set_attributes(span, attributes)

        if status == "completed":

            mark_success(span)

        elif status != "incomplete":

            mark_error(span, "investigation_failed")

    except Exception:

        pass


def record_llm_response(span, response):

    if span is None:
        return

    try:

        usage = response.usage_metadata

        candidates = response.candidates or []

        finish = (
            candidates[0].finish_reason
            if candidates else None
        )

        finish_reason = getattr(
            finish, "value", str(finish)
        )

        allowed_finish_reasons = {
            "STOP",
            "MAX_TOKENS",
            "SAFETY",
            "RECITATION",
            "OTHER",
            "BLOCKLIST",
            "PROHIBITED_CONTENT",
            "SPII",
            "MALFORMED_FUNCTION_CALL",
        }

        attributes = {
            "gen_ai.response.finish_reason": (
                finish_reason
                if finish_reason in allowed_finish_reasons
                else "UNKNOWN"
            ),
            "sre.llm.requested_tool_calls": len(
                response.function_calls or []
            ),
            "sre.llm.usage_available": (
                usage is not None
                and usage.total_token_count is not None
            ),
        }

        if usage is not None:

            attributes.update({
                "gen_ai.usage.input_tokens":
                    usage.prompt_token_count,
                "gen_ai.usage.output_tokens":
                    usage.candidates_token_count,
                "sre.llm.thinking_tokens":
                    usage.thoughts_token_count,
                "sre.llm.total_tokens":
                    usage.total_token_count,
            })

        set_attributes(span, attributes)

    except Exception:

        pass


@contextmanager
def llm_span(stage, model, request_number):

    with safe_span(f"llm.{stage}") as span:

        set_attributes(span, {
            "gen_ai.provider.name": "google",
            "gen_ai.operation.name": "generate_content",
            "gen_ai.request.model": model,
            "sre.llm.stage": stage,
            "sre.llm.request_number": request_number,
        })

        yield span


@contextmanager
def mcp_span(tool_name, request_number):

    with safe_span("mcp.tool") as span:

        set_attributes(span, {
            "sre.mcp.tool_name": tool_name,
            "sre.mcp.request_number": request_number,
            "sre.mcp.transport": "stdio",
        })

        yield span


def record_mcp_result(span, result):

    if span is None:
        return

    try:

        success = result.get("success") is True

        set_attributes(span, {
            "sre.mcp.success": success,
            "sre.mcp.latency_ms": result.get("latency_ms"),
            "sre.mcp.evidence_accepted": (
                success and "evidence_id" in result
            ),
        })

        if success:

            mark_success(span)

        else:

            mark_error(span, "tool_failed")

    except Exception:

        pass


def record_rag_result(span, result):

    if span is None:
        return

    try:

        from agents.rag_metrics import summarize_rag

        metrics = summarize_rag(result)

        allowed_fields = (
            "status",
            "retrieval_requests",
            "retrieval_latency_ms",
            "embedding_requests",
            "embedding_api_attempts",
            "embedding_latency_ms",
            "vector_search_latency_ms",
            "retrieved_chunks",
            "included_context_chunks",
            "context_characters",
            "estimated_context_tokens",
            "available_runbook_references",
            "error_code",
        )

        attributes = {
            f"sre.rag.{key}": metrics.get(key)
            for key in allowed_fields
        }

        set_attributes(span, attributes)

        if result.status in ("completed", "no_results"):

            mark_success(span)

        elif result.status == "timeout":

            mark_error(span, "rag_timeout")

        elif result.status == "failed":

            mark_error(span, "rag_failed")

    except Exception:

        pass
