from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PROMETHEUS_RULES_PATH = (
    PROJECT_ROOT
    / "observability"
    / "alerting"
    / "prometheus-rules.yaml"
)

# Alerts provided by the installed monitoring stack,
# rather than our custom PrometheusRule manifest.
APPROVED_EXTERNAL_ALERTS = frozenset({
    "CPUThrottlingHigh",
})
