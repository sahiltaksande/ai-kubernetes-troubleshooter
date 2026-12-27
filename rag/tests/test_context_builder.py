import unittest

from rag.configuration.retrieval_settings import (
    RetrievalSettings,
)

from rag.retrieval.schemas import (
    RetrievedChunk,
    RetrievalResult,
    RetrievalFilters,
    RetrievalMetrics,
)

from rag.retrieval.context_builder import (
    RunbookContextBuilder,
    ContextBuildError,
    SAFETY_INSTRUCTIONS,
)


def make_chunk(
    chunk_id="chunk-1",
    score=0.85,
    content="Inspect container termination reasons.",
):

    return RetrievedChunk(
        chunk_id=chunk_id,
        runbook_id="RB-003",
        title="Kubernetes Container OOMKilled",
        version="1.0.0",
        category="kubernetes",
        incident_type="oom_killed",
        severity="critical",
        section="Diagnostic Procedure",
        source="runbooks/kubernetes/oom-killed.md",
        content=content,
        score=score,
        diagnostic_tools=["get_pod_details"],
        approval_required=True,
    )


def make_result(chunks):

    return RetrievalResult(
        status="completed" if chunks else "no_results",
        query="Investigate container memory exhaustion",
        filters=RetrievalFilters(),
        chunks=chunks,
        metrics=RetrievalMetrics(
            embedding_requests=1,
            embedding_api_attempts=1,
            embedding_latency_ms=10.0,
            search_latency_ms=5.0,
            total_latency_ms=15.0,
            requested_top_k=5,
            returned_chunks=len(chunks),
            score_threshold=0.5,
        ),
    )


class TestContextBuilder(unittest.TestCase):

    def setUp(self):

        self.builder = RunbookContextBuilder(
            settings=RetrievalSettings(),
        )

    def test_successful_context_build(self):

        result = self.builder.build(
            make_result([make_chunk()])
        )

        self.assertEqual(result.status, "completed")

        self.assertEqual(len(result.citations), 1)

        self.assertIn(
            "Inspect container termination reasons.",
            result.context,
        )

    def test_safety_header_always_present(self):

        result = self.builder.build(
            make_result([make_chunk()])
        )

        self.assertTrue(
            result.context.startswith(
                SAFETY_INSTRUCTIONS
            )
        )

    def test_no_results_preserves_safety(self):

        result = self.builder.build(
            make_result([])
        )

        self.assertEqual(result.status, "no_results")

        self.assertEqual(result.citations, [])

        self.assertEqual(
            result.context,
            SAFETY_INSTRUCTIONS.strip(),
        )

        self.assertTrue(result.limitations)

    def test_duplicate_chunks_removed(self):

        chunk = make_chunk()

        result = self.builder.build(
            make_result([chunk, chunk])
        )

        self.assertEqual(
            result.metrics.duplicate_chunks,
            1,
        )

        self.assertEqual(
            result.metrics.included_chunks,
            1,
        )

    def test_ranked_by_similarity(self):

        low = make_chunk(
            chunk_id="low",
            score=0.60,
        )

        high = make_chunk(
            chunk_id="high",
            score=0.95,
        )

        result = self.builder.build(
            make_result([low, high])
        )

        self.assertEqual(
            result.citations[0].chunk_id,
            "high",
        )

    def test_sequential_reference_ids(self):

        chunks = [
            make_chunk(chunk_id=f"chunk-{i}")
            for i in range(3)
        ]

        result = self.builder.build(
            make_result(chunks)
        )

        self.assertEqual(
            [
                citation.reference_id
                for citation in result.citations
            ],
            ["R1", "R2", "R3"],
        )

    def test_source_attribution(self):

        result = self.builder.build(
            make_result([make_chunk()])
        )

        citation = result.citations[0]

        self.assertEqual(citation.runbook_id, "RB-003")

        self.assertEqual(
            citation.source,
            "runbooks/kubernetes/oom-killed.md",
        )

        self.assertEqual(citation.version, "1.0.0")

    def test_context_budget_enforced(self):

        builder = RunbookContextBuilder(
            settings=RetrievalSettings(
                max_context_chars=1000,
            )
        )

        chunks = [
            make_chunk(
                chunk_id=f"chunk-{i}",
                content="x" * 200,
            )
            for i in range(5)
        ]

        result = builder.build(
            make_result(chunks)
        )

        self.assertLessEqual(
            len(result.context),
            1000,
        )

        self.assertGreater(
            result.metrics.budget_excluded_chunks,
            0,
        )

        self.assertEqual(result.status, "partial")

    def test_oversized_chunk_not_truncated(self):

        builder = RunbookContextBuilder(
            settings=RetrievalSettings(
                max_context_chars=1000,
            )
        )

        result = builder.build(
            make_result([
                make_chunk(content="x" * 2000)
            ])
        )

        self.assertEqual(result.citations, [])

        self.assertEqual(
            result.metrics.budget_excluded_chunks,
            1,
        )

        self.assertNotIn("x" * 100, result.context)

        self.assertEqual(result.status, "partial")

    def test_smaller_chunk_after_oversized_chunk(self):

        builder = RunbookContextBuilder(
            settings=RetrievalSettings(
                max_context_chars=1000,
            )
        )

        chunks = [
            make_chunk(
                chunk_id="large",
                score=0.95,
                content="x" * 2000,
            ),
            make_chunk(
                chunk_id="small",
                score=0.80,
                content="Inspect pod status.",
            ),
        ]

        result = builder.build(
            make_result(chunks)
        )

        self.assertEqual(len(result.citations), 1)

        self.assertEqual(
            result.citations[0].chunk_id,
            "small",
        )

        self.assertEqual(
            result.citations[0].reference_id,
            "R1",
        )

    def test_invalid_result_rejected(self):

        with self.assertRaises(ContextBuildError):

            self.builder.build({})

    def test_context_metrics_consistency(self):

        result = self.builder.build(
            make_result([make_chunk()])
        )

        self.assertEqual(
            result.metrics.context_characters,
            len(result.context),
        )

        self.assertEqual(
            result.metrics.included_chunks,
            len(result.citations),
        )

        self.assertGreater(
            result.metrics.estimated_tokens,
            0,
        )

        self.assertLessEqual(
            result.metrics.context_budget_utilization_percent,
            100,
        )

    def test_citation_markers_present(self):

        result = self.builder.build(
            make_result([make_chunk()])
        )

        self.assertIn("[R1]", result.context)

        self.assertIn("[/END R1]", result.context)

    def test_deterministic_context(self):

        retrieval = make_result([
            make_chunk(chunk_id="chunk-2"),
            make_chunk(chunk_id="chunk-1"),
        ])

        first = self.builder.build(retrieval)

        second = self.builder.build(retrieval)

        self.assertEqual(
            first.model_dump(),
            second.model_dump(),
        )


if __name__ == "__main__":

    unittest.main()
