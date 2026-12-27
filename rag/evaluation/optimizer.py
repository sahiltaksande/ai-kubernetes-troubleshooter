import json

from pathlib import Path

from rag.evaluation.dataset_loader import (
    load_evaluation_dataset,
)

from rag.evaluation.evaluator import (
    RetrievalEvaluator,
)

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.chunker import chunk_documents

from rag.evaluation.evaluation_cli import (
    write_json,
)


OUTPUT_DIR = Path(".local/rag/evaluation")

TOP_K_VALUES = [3, 5, 7, 9, 12]

THRESHOLDS = [
    0.50,
    0.55,
    0.60,
    0.625,
    0.65,
    0.675,
    0.70,
    0.725,
    0.75,
    0.775,
    0.80,
    0.825,
]


def main():

    candidates = json.loads(
        (OUTPUT_DIR / "candidates.json")
        .read_text(encoding="utf-8")
    )

    dataset = load_evaluation_dataset()

    corpus = chunk_documents(
        load_knowledge_base()
    )

    expected_cases = [
        case.model_dump(mode="json")
        for case in dataset.cases
    ]

    cached_cases = [
        record["case"]
        for record in candidates["records"]
    ]

    if (
        candidates["dataset_version"]
        != dataset.dataset_version
        or cached_cases != expected_cases
    ):

        raise RuntimeError(
            "Cached evaluation dataset is outdated."
        )

    fingerprints = {
        str(chunk.chunk_id): {
            "content_hash": chunk.content_hash,
            "document_hash": chunk.document_hash,
        }
        for chunk in corpus
    }

    if (
        candidates["corpus_fingerprints"]
        != fingerprints
    ):

        raise RuntimeError(
            "Cached evaluation corpus is outdated."
        )

    evaluator = RetrievalEvaluator(
        retriever=None,
        corpus_chunks=corpus,
    )

    configurations = []

    for top_k in TOP_K_VALUES:

        for threshold in THRESHOLDS:

            report = evaluator.evaluate_candidates(
                candidates,
                top_k=top_k,
                score_threshold=threshold,
            )

            summary = report["summary"]

            objective_score = (
                0.25 * summary["top_1_accuracy"]
                + 0.20 * summary["mean_precision_at_k"]
                + 0.20 * summary["mean_runbook_coverage"]
                + 0.15 * summary["mean_section_coverage"]
                + 0.20 * summary[
                    "out_of_domain_rejection_rate"
                ]
            )

            meets_requirements = (
                summary["hit_rate"] >= 0.96
                and summary["top_1_accuracy"] >= 0.96
                and summary[
                    "out_of_domain_rejection_rate"
                ] >= 0.80
            )

            configurations.append({
                "top_k": top_k,
                "score_threshold": threshold,
                "objective_score": round(
                    objective_score,
                    6,
                ),
                "meets_requirements": meets_requirements,
                **summary,
            })

    ranked = sorted(
        configurations,
        key=lambda row: (
            -int(row["meets_requirements"]),
            -row["objective_score"],
            row["average_estimated_context_tokens"],
            row["top_k"],
            -row["score_threshold"],
        ),
    )

    eligible = [
        row
        for row in ranked
        if row["meets_requirements"]
    ]

    print("=" * 75)
    print("RAG RETRIEVAL HYPERPARAMETER OPTIMIZATION")
    print("=" * 75)

    print("Configurations evaluated:", len(ranked))
    print("Eligible configurations:", len(eligible))

    print("\nTOP 10 CONFIGURATIONS\n")

    for rank, row in enumerate(
        ranked[:10],
        start=1,
    ):

        print(
            f"{rank:2}. "
            f"K={row['top_k']:2} | "
            f"Threshold={row['score_threshold']:.3f} | "
            f"Precision={row['mean_precision_at_k']:.3f} | "
            f"Coverage={row['mean_runbook_coverage']:.3f} | "
            f"Rejection={row['out_of_domain_rejection_rate']:.3f} | "
            f"Tokens={row['average_estimated_context_tokens']:.1f} | "
            f"Score={row['objective_score']:.4f}"
        )

    best = ranked[0]

    print("\nBEST CANDIDATE CONFIGURATION\n")

    print(json.dumps(best, indent=4))

    baseline = next(
        row
        for row in configurations
        if row["top_k"] == 5
        and row["score_threshold"] == 0.50
    )

    baseline_tokens = baseline[
        "average_estimated_context_tokens"
    ]

    optimized_tokens = best[
        "average_estimated_context_tokens"
    ]

    token_reduction = (
        (baseline_tokens - optimized_tokens)
        / baseline_tokens * 100
        if baseline_tokens
        else 0.0
    )

    result = {
        "dataset_version": dataset.dataset_version,
        "configurations_evaluated": len(ranked),
        "eligible_configurations": len(eligible),
        "baseline": baseline,
        "best_candidate": best,
        "estimated_context_token_reduction_percent": (
            round(token_reduction, 2)
        ),
        "additional_embedding_requests": 0,
        "ranked_configurations": ranked,
    }

    write_json(
        OUTPUT_DIR / "optimization_report.json",
        result,
    )

    print("\nBASELINE COMPARISON")

    print(
        "Baseline estimated context tokens:",
        baseline_tokens,
    )

    print(
        "Optimized estimated context tokens:",
        optimized_tokens,
    )

    print(
        "Estimated context token reduction:",
        round(token_reduction, 2),
        "%",
    )

    if eligible:

        print(
            "\nCandidate meets development "
            "acceptance requirements."
        )

    else:

        print(
            "\nWARNING: No configuration meets "
            "all acceptance requirements."
        )

    print("Additional embedding requests: 0")

    print(
        "Report:",
        OUTPUT_DIR / "optimization_report.json",
    )

    print("\nOptimization completed.")

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
