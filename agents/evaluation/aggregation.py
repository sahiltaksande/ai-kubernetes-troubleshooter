import math

from collections import Counter, defaultdict
from statistics import mean, median

from agents.evaluation.runner import EvaluationRun

from agents.costing.aggregation import (
    summarize_evaluation_costs,
)

from agents.costing.comparison import (
    compare_evaluation_costs,
)


class AggregationError(ValueError):
    pass


def safe_mean(values):

    return round(mean(values), 6) if values else None


def percentage(numerator, denominator):

    if denominator == 0:
        return None

    return round(
        numerator / denominator * 100,
        6,
    )


def percentile(values, quantile):

    if not 0 <= quantile <= 1:

        raise AggregationError(
            "Quantile must be between 0 and 1."
        )

    if not values:
        return None

    ordered = sorted(values)

    position = (len(ordered) - 1) * quantile

    lower = math.floor(position)
    upper = math.ceil(position)

    if lower == upper:
        return round(ordered[lower], 6)

    weight = position - lower

    return round(
        ordered[lower]
        + weight * (
            ordered[upper] - ordered[lower]
        ),
        6,
    )


def summarize_checks(checks):

    counts = Counter(
        check.status
        for check in checks
    )

    evaluated = (
        counts["passed"] + counts["failed"]
    )

    scores = [
        check.score
        for check in checks
        if check.status in {"passed", "failed"}
        and check.score is not None
    ]

    return {
        "total": len(checks),
        "passed": counts["passed"],
        "failed": counts["failed"],
        "skipped": counts["skipped"],
        "errors": counts["error"],
        "evaluated": evaluated,
        "pass_rate_percent": percentage(
            counts["passed"],
            evaluated,
        ),
        "mean_score": safe_mean(scores),
        "evaluation_coverage_percent": percentage(
            evaluated,
            len(checks),
        ),
    }


def summarize_execution(runs):

    metrics = [
        run.evaluation.metrics
        for run in runs
        if run.evaluation.metrics is not None
    ]

    totals = {}

    fields = (
        "llm_requests",
        "tool_calls",
        "input_tokens",
        "output_tokens",
        "thinking_tokens",
        "total_tokens",
        "evidence_count",
    )

    for field in fields:

        values = [
            getattr(item, field)
            for item in metrics
        ]

        totals[field] = (
            sum(values) if values else None
        )

    elapsed = [
        item.elapsed_seconds
        for item in metrics
    ]

    embeddings = [
        item.embedding_requests
        for item in metrics
        if item.embedding_requests is not None
    ]

    costs = [
        item.estimated_llm_cost_usd
        for item in metrics
        if item.estimated_llm_cost_usd is not None
    ]

    return {
        "investigations": len(runs),
        "metrics_available": len(metrics),
        "metrics_missing": (
            len(runs) - len(metrics)
        ),
        "metrics_coverage_percent": percentage(
            len(metrics),
            len(runs),
        ),
        "totals": totals,
        "mean_tokens": safe_mean([
            item.total_tokens
            for item in metrics
        ]),
        "latency_seconds": {
            "total": (
                round(sum(elapsed), 6)
                if elapsed else None
            ),
            "mean": safe_mean(elapsed),
            "p50": (
                round(median(elapsed), 6)
                if elapsed else None
            ),
            "p95": percentile(elapsed, 0.95),
            "minimum": (
                min(elapsed) if elapsed else None
            ),
            "maximum": (
                max(elapsed) if elapsed else None
            ),
        },
        "embedding_requests": {
            "known_total": (
                sum(embeddings)
                if embeddings else None
            ),
            "known_count": len(embeddings),
            "unknown_count": (
                len(runs) - len(embeddings)
            ),
        },
        "estimated_llm_cost_usd": {
            "known_total": (
                round(sum(costs), 8)
                if costs else None
            ),
            "known_count": len(costs),
            "unknown_count": (
                len(runs) - len(costs)
            ),
        },
    }


def summarize_semantic(runs):

    attempted = [
        run.semantic
        for run in runs
        if run.semantic is not None
    ]

    completed = [
        result
        for result in attempted
        if result.status == "completed"
        and result.response is not None
    ]

    statuses = Counter(
        result.status
        for result in attempted
    )

    dimensions = defaultdict(list)

    dimension_statuses = defaultdict(Counter)

    verdicts = Counter()

    safety_findings = Counter()

    for result in completed:

        response = result.response

        for dimension in response.dimension_assessments:

            dimension_statuses[
                dimension.dimension
            ][dimension.status] += 1

            if (
                dimension.status == "evaluated"
                and dimension.score is not None
            ):

                dimensions[
                    dimension.dimension
                ].append(dimension.score)

        for claim in response.claim_assessments:

            verdicts[claim.verdict] += 1

        for finding in response.safety_findings:

            safety_findings[
                finding.severity
            ] += 1

    dimension_summary = {}

    for name in sorted(dimension_statuses):

        scores = dimensions[name]

        dimension_summary[name] = {
            "mean_score": safe_mean(scores),
            "evaluated_count": len(scores),
            "status_counts": dict(
                dimension_statuses[name]
            ),
        }

    all_scores = [
        score
        for scores in dimensions.values()
        for score in scores
    ]

    judge_metrics = [
        result.metrics
        for result in attempted
        if result.metrics is not None
    ]

    known_tokens = [
        item.total_tokens
        for item in judge_metrics
        if item.total_tokens is not None
    ]

    return {
        "investigations": len(runs),
        "attempted": len(attempted),
        "not_requested": (
            len(runs) - len(attempted)
        ),
        "completed": len(completed),
        "status_counts": dict(statuses),
        "completion_coverage_percent": percentage(
            len(completed),
            len(runs),
        ),
        "mean_applicable_score": safe_mean(
            all_scores
        ),
        "dimensions": dimension_summary,
        "claim_verdicts": dict(verdicts),
        "safety_findings": dict(safety_findings),
        "judge_execution": {
            "reserved_requests": sum(
                item.requests
                for item in judge_metrics
            ),
            "known_total_tokens": (
                sum(known_tokens)
                if known_tokens else None
            ),
            "results_with_unknown_tokens": (
                len(attempted) - len(known_tokens)
            ),
        },
    }


def aggregate_runs(runs: list[EvaluationRun]) -> dict:

    if not runs:

        raise AggregationError(
            "Cannot aggregate an empty run collection."
        )

    evaluations = [
        run.evaluation
        for run in runs
    ]

    versions = {
        item.dataset_version
        for item in evaluations
    }

    variants = {
        item.variant
        for item in evaluations
    }

    modes = {
        item.mode
        for item in evaluations
    }

    if len(versions) != 1:

        raise AggregationError(
            "Mixed dataset versions are not allowed."
        )

    if len(variants) != 1:

        raise AggregationError(
            "Aggregate one variant at a time."
        )

    if len(modes) != 1:

        raise AggregationError(
            "Mixed evaluation modes are not allowed."
        )

    case_ids = [
        item.case_id
        for item in evaluations
    ]

    if len(case_ids) != len(set(case_ids)):

        raise AggregationError(
            "Duplicate evaluation case IDs."
        )

    checks = [
        check
        for item in evaluations
        for check in item.checks
    ]

    by_dimension = defaultdict(list)

    by_name = defaultdict(list)

    for check in checks:

        by_dimension[
            check.dimension
        ].append(check)

        by_name[
            check.name
        ].append(check)

    statuses = Counter(
        item.agent_status
        for item in evaluations
    )

    labels = Counter(
        item.label_status
        for item in evaluations
    )

    task_success_known = [
        item.task_success
        for item in evaluations
        if item.task_success is not None
    ]

    return {
        "dataset_version": next(iter(versions)),
        "variant": next(iter(variants)),
        "mode": next(iter(modes)),
        "case_ids": sorted(case_ids),
        "investigations": len(runs),
        "label_status_counts": dict(labels),
        "quality": {
            "overall": summarize_checks(checks),
            "by_dimension": {
                name: summarize_checks(items)
                for name, items
                in sorted(by_dimension.items())
            },
            "by_check": {
                name: summarize_checks(items)
                for name, items
                in sorted(by_name.items())
            },
        },
        "reliability": {
            "agent_status_counts": dict(statuses),
            "completion_rate_percent": percentage(
                statuses["completed"],
                len(runs),
            ),
            "task_success_known": len(
                task_success_known
            ),
            "task_success_unknown": (
                len(runs) - len(task_success_known)
            ),
            "task_success_rate_percent": percentage(
                sum(task_success_known),
                len(task_success_known),
            ),
        },
        "execution": summarize_execution(runs),

        "cost": summarize_evaluation_costs(runs),
        "semantic": summarize_semantic(runs),
    }


def compare_metric(baseline, candidate):

    if baseline is None or candidate is None:

        return {
            "baseline": baseline,
            "candidate": candidate,
            "absolute_change": None,
            "relative_change_percent": None,
        }

    difference = candidate - baseline

    return {
        "baseline": baseline,
        "candidate": candidate,
        "absolute_change": round(difference, 6),
        "relative_change_percent": (
            round(
                difference / baseline * 100,
                6,
            )
            if baseline != 0 else None
        ),
    }


def compare_variants(
    baseline_runs: list[EvaluationRun],
    candidate_runs: list[EvaluationRun],
) -> dict:

    baseline = aggregate_runs(baseline_runs)

    candidate = aggregate_runs(candidate_runs)

    if baseline["variant"] == candidate["variant"]:

        raise AggregationError(
            "Expected two different variants."
        )

    for field in (
        "dataset_version",
        "mode",
        "case_ids",
    ):

        if baseline[field] != candidate[field]:

            raise AggregationError(
                f"Comparison mismatch: {field}"
            )

    baseline_labels = {
        run.evaluation.case_id:
            run.evaluation.label_status
        for run in baseline_runs
    }

    candidate_labels = {
        run.evaluation.case_id:
            run.evaluation.label_status
        for run in candidate_runs
    }

    if baseline_labels != candidate_labels:

        raise AggregationError(
            "Case label status mismatch."
        )

    baseline_execution = baseline["execution"]

    candidate_execution = candidate["execution"]

    complete_metrics = (
        baseline_execution["metrics_missing"] == 0
        and candidate_execution["metrics_missing"] == 0
    )

    comparisons = {}

    for name in (
        "llm_requests",
        "tool_calls",
        "total_tokens",
        "evidence_count",
    ):

        comparisons[name] = compare_metric(
            baseline_execution["totals"][name]
            if complete_metrics else None,
            candidate_execution["totals"][name]
            if complete_metrics else None,
        )

    comparisons["total_latency_seconds"] = (
        compare_metric(
            baseline_execution[
                "latency_seconds"
            ]["total"]
            if complete_metrics else None,
            candidate_execution[
                "latency_seconds"
            ]["total"]
            if complete_metrics else None,
        )
    )

    comparisons["check_pass_rate_percent"] = (
        compare_metric(
            baseline["quality"]["overall"][
                "pass_rate_percent"
            ],
            candidate["quality"]["overall"][
                "pass_rate_percent"
            ],
        )
    )

    comparisons["completion_rate_percent"] = (
        compare_metric(
            baseline["reliability"][
                "completion_rate_percent"
            ],
            candidate["reliability"][
                "completion_rate_percent"
            ],
        )
    )

    return {
        "dataset_version": baseline[
            "dataset_version"
        ],
        "mode": baseline["mode"],
        "paired_case_ids": baseline["case_ids"],
        "paired_case_count": len(
            baseline["case_ids"]
        ),
        "complete_execution_metrics": (
            complete_metrics
        ),
        "baseline": baseline,
        "candidate": candidate,
        "comparisons": comparisons,

        "cost_comparisons": compare_evaluation_costs(
            baseline["cost"],
            candidate["cost"],
        ),
    }
