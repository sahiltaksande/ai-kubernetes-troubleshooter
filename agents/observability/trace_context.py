def extract_trace_id(span) -> str | None:
    """
    Extract a valid, sampled OpenTelemetry trace ID.

    Return None when telemetry is unavailable,
    disabled, unsampled or invalid.

    A returned trace ID does not guarantee
    successful export to the telemetry backend.
    """

    if span is None:
        return None

    try:

        context = span.get_span_context()

        if not context.is_valid:
            return None

        if not context.trace_flags.sampled:
            return None

        if not span.is_recording():
            return None

        trace_id = context.trace_id

        if type(trace_id) is not int:
            return None

        if not 0 < trace_id < (1 << 128):
            return None

        return format(trace_id, "032x")

    except Exception:

        return None
