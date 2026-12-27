import time

from collections import defaultdict
from statistics import mean

from rag.evaluation.metrics import (
    evaluate_retrieval,
    aggregate_metrics,
)

from rag.retrieval.context_builder import (
    RunbookContextBuilder,
)

from rag.retrieval.schemas import (
    RetrievalResult,
    RetrievalMetrics,
)


class EvaluationError(RuntimeError):

    pass


class RetrievalEvaluator:

    def __init__(
        self,
        retriever,
        corpus_chunks,
        context_builder=None,
    ):

        self.retriever = retriever

        self.corpus_chunks = list(corpus_chunks)

        self.context_builder = (
            context_builder
            if context_builder is not None
            else RunbookContextBuilder()
        )

    def collect_candidates(
        self,
        dataset,
        *,
        candidate_top_k=20,
        progress=None,
    ):

        started = time.monotonic()

        records = []

        for index, case in enumerate(
            dataset.cases,
            start=1,
        ):

            try:

                result = self.retriever.retrieve(
                    case.query,
                    top_k=candidate_top_k,
                    score_threshold=0.0,
                )

            except Exception as error:

                raise EvaluationError(
                    f"Retrieval failed for {case.id}: "
                    f"{type(error).__name__}"
                ) from None

            records.append({
                "case": case.model_dump(mode="json"),
                "retrieval": result.model_dump(mode="json"),
            })

            if progress:

                progress(
                    f"[{index}/{len(dataset.cases)}] "
                    f"{case.id} | "
                    f"{case.category} | "
                    f"Candidates: {len(result.chunks)} | "
                    f"Latency: "
                    f"{result.metrics.total_latency_ms:.2f} ms"
                )

        return {
            "dataset_version": dataset.dataset_version,
            "candidate_top_k": candidate_top_k,
            "candidate_score_threshold": 0.0,
            "embedding_model": (
                self.retriever.store.embeddings.model_id
            ),
            "embedding_dimensions": (
                self.retriever.store.embeddings.dimensions
            ),
            "collection": (
                self.retriever.store.collection_name
            ),
            "collection_duration_seconds": round(
                time.monotonic() - started,
                3,
            ),
            "records": records,
        }

    def evaluate_candidates(
        self,
        candidate_data,
        *,
        top_k=5,
        score_threshold=0.50,
    ):

        from rag.evaluation.schemas import EvaluationCase

        if (
            type(top_k) is not int
            or not 1 <= top_k <= candidate_data["candidate_top_k"]
        ):

            raise EvaluationError(
                "Invalid evaluation Top-K."
            )

        if not 0 <= score_threshold <= 1:

            raise EvaluationError(
                "Invalid evaluation score threshold."
            )

        results = []

        category_results = defaultdict(list)

        for record in candidate_data["records"]:

            case = EvaluationCase.model_validate(
                record["case"]
            )

            original = RetrievalResult.model_validate(
                record["retrieval"]
            )

            selected = [
                chunk
                for chunk in original.chunks
                if chunk.score >= score_threshold
            ][:top_k]

            metrics_data = original.metrics.model_dump()

            metrics_data.update({
                "requested_top_k": top_k,
                "returned_chunks": len(selected),
                "score_threshold": float(score_threshold),
            })

            filtered = RetrievalResult(
                status=(
                    "completed"
                    if selected
                    else "no_results"
                ),
                query=original.query,
                filters=original.filters,
                chunks=selected,
                metrics=RetrievalMetrics.model_validate(
                    metrics_data
                ),
            )

            context = self.context_builder.build(
                filtered
            )

            quality = evaluate_retrieval(
                case,
                selected,
                self.corpus_chunks,
                top_k=top_k,
            )

            row = {
                **quality,

                "query": case.query,

                "expected_runbooks": (
                    case.expected_runbooks
                ),

                "expected_sections": (
                    case.expected_sections
                ),

                "retrieved_runbooks": [
                    chunk.runbook_id
                    for chunk in selected
                ],

                "retrieved_sections": [
                    chunk.section
                    for chunk in selected
                ],

                "similarity_scores": [
                    round(chunk.score, 6)
                    for chunk in selected
                ],

                "candidate_retrieval_latency_ms": (
                    original.metrics.total_latency_ms
                ),

                "embedding_latency_ms": (
                    original.metrics.embedding_latency_ms
                ),

                "search_latency_ms": (
                    original.metrics.search_latency_ms
                ),

                "embedding_requests": (
                    original.metrics.embedding_requests
                ),

                "embedding_api_attempts": (
                    original.metrics.embedding_api_attempts
                ),

                "context_characters": (
                    context.metrics.context_characters
                ),

                "estimated_context_tokens": (
                    context.metrics.estimated_tokens
                ),

                "included_context_chunks": (
                    context.metrics.included_chunks
                ),

                "budget_excluded_chunks": (
                    context.metrics.budget_excluded_chunks
                ),
            }

            results.append(row)

            category_results[case.category].append(row)

        if not results:

            raise EvaluationError(
                "No evaluation records available."
            )

        summary = aggregate_metrics(results)

        def average(key):

            return round(
                mean(row[key] for row in results),
                3,
            )

        latencies = sorted(
            row["candidate_retrieval_latency_ms"]
            for row in results
        )

        import math

        p95_index = math.ceil(
            len(latencies) * 0.95
        ) - 1

        summary.update({

            "average_candidate_retrieval_latency_ms": (
                average("candidate_retrieval_latency_ms")
            ),

            "p95_candidate_retrieval_latency_ms": (
                latencies[p95_index]
            ),

            "average_embedding_latency_ms": (
                average("embedding_latency_ms")
            ),

            "average_search_latency_ms": (
                average("search_latency_ms")
            ),

            "total_embedding_requests": sum(
                row["embedding_requests"]
                for row in results
            ),

            "total_embedding_api_attempts": sum(
                row["embedding_api_attempts"]
                for row in results
            ),

            "average_context_characters": (
                average("context_characters")
            ),

            "average_estimated_context_tokens": (
                average("estimated_context_tokens")
            ),

            "average_included_context_chunks": (
                average("included_context_chunks")
            ),
        })

        return {
            "dataset_version": (
                candidate_data["dataset_version"]
            ),

            "configuration": {
                "top_k": top_k,
                "score_threshold": score_threshold,
                "candidate_top_k": (
                    candidate_data["candidate_top_k"]
                ),
                "embedding_model": (
                    candidate_data["embedding_model"]
                ),
                "embedding_dimensions": (
                    candidate_data["embedding_dimensions"]
                ),
                "collection": candidate_data["collection"],
                "max_context_characters": (
                    self.context_builder.settings
                    .max_context_chars
                ),
            },

            "summary": summary,

            "category_metrics": {
                category: aggregate_metrics(rows)
                for category, rows
                in sorted(category_results.items())
            },

            "cases": results,
        }
