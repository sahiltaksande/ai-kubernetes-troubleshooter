from agents.costing.combined_cost import (
    combine_costs,
    summarize_costs,
)


def summarize_evaluation_costs(runs) -> dict:

    runs = list(runs)

    llm_costs = []

    embedding_costs = []

    investigation_costs = []

    judge_costs = []

    evaluated_run_costs = []

    embedding_tokens = []

    for run in runs:

        metrics = run.evaluation.metrics

        llm_cost = (
            metrics.estimated_llm_cost_usd
            if metrics is not None
            else None
        )

        embedding_cost = (
            metrics.estimated_embedding_cost_usd
            if metrics is not None
            else None
        )

        investigation_cost = combine_costs(
            llm_cost,
            embedding_cost,
        )

        if run.semantic is None:

            judge_cost = 0.0

        elif run.semantic.metrics is None:

            judge_cost = None

        else:

            judge_cost = (
                run.semantic.metrics.estimated_cost_usd
            )

        evaluated_run_cost = combine_costs(
            investigation_cost,
            judge_cost,
        )

        llm_costs.append(llm_cost)

        embedding_costs.append(embedding_cost)

        investigation_costs.append(investigation_cost)

        judge_costs.append(judge_cost)

        evaluated_run_costs.append(evaluated_run_cost)

        if (
            metrics is not None
            and metrics.embedding_input_tokens is not None
        ):

            embedding_tokens.append(
                metrics.embedding_input_tokens
            )

    return {
        "currency": "USD",

        "investigations": len(runs),

        "llm_cost_usd":
            summarize_costs(llm_costs),

        "embedding_cost_usd":
            summarize_costs(embedding_costs),

        "investigation_cost_usd":
            summarize_costs(investigation_costs),

        "judge_cost_usd":
            summarize_costs(judge_costs),

        "evaluated_run_cost_usd":
            summarize_costs(evaluated_run_costs),

        "embedding_input_tokens": {

            "known_total": (
                sum(embedding_tokens)
                if embedding_tokens
                else None
            ),

            "known_count": len(embedding_tokens),

            "unknown_count": (
                len(runs) - len(embedding_tokens)
            ),
        },
    }
