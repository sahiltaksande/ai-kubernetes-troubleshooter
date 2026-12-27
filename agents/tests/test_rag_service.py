import asyncio
import time
import unittest

from unittest.mock import Mock

from agents.configuration.rag_settings import (
    AgentRAGSettings,
)

from agents.rag_service import (
    AgentRAGService,
    RAGUnavailableError,
)

from agents.rag_schemas import AgentRAGResult

from rag.retrieval.schemas import (
    RetrievalResult,
    RetrievalFilters,
    RetrievalMetrics,
)

from rag.retrieval.context_builder import (
    RunbookContextBuilder,
)


def make_empty_retrieval(query):

    retrieval = RetrievalResult(
        status="no_results",
        query=query,
        filters=RetrievalFilters(),
        chunks=[],
        metrics=RetrievalMetrics(
            embedding_requests=1,
            embedding_api_attempts=1,
            embedding_latency_ms=100.0,
            search_latency_ms=10.0,
            total_latency_ms=120.0,
            requested_top_k=7,
            returned_chunks=0,
            score_threshold=0.60,
        ),
    )

    context = RunbookContextBuilder().build(
        retrieval
    )

    return retrieval, context


class TestAgentRAGService(
    unittest.IsolatedAsyncioTestCase
):

    async def test_disabled_skips_execution(self):

        executor = Mock()

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=False
            ),
            retrieval_executor=executor,
        )

        result = await service.retrieve_async(
            "Investigate pod failure"
        )

        self.assertEqual(
            result.status,
            "disabled",
        )

        self.assertEqual(
            result.retrieval_requests,
            0,
        )

        executor.assert_not_called()

    async def test_no_results(self):

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True
            ),
            retrieval_executor=make_empty_retrieval,
        )

        result = await service.retrieve_async(
            "Unsupported query"
        )

        self.assertEqual(
            result.status,
            "no_results",
        )

        self.assertEqual(
            result.retrieval_requests,
            1,
        )

        self.assertIsNotNone(result.context)

        self.assertEqual(
            result.context.citations,
            [],
        )

        self.assertEqual(
            result.retrieval_metrics.embedding_requests,
            1,
        )

    async def test_failure_is_sanitized(self):

        executor = Mock(
            side_effect=RuntimeError(
                "Sensitive synthetic error"
            )
        )

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True
            ),
            retrieval_executor=executor,
        )

        result = await service.retrieve_async(
            "Investigate pod failure"
        )

        self.assertEqual(
            result.status,
            "failed",
        )

        self.assertEqual(
            result.error_code,
            "RAG_RETRIEVAL_FAILED",
        )

        self.assertNotIn(
            "Sensitive synthetic error",
            result.model_dump_json(),
        )

        executor.assert_called_once()

    async def test_timeout(self):

        def slow_executor(query):

            time.sleep(1.3)

            return make_empty_retrieval(query)

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True,
                timeout_seconds=1,
            ),
            retrieval_executor=slow_executor,
        )

        result = await service.retrieve_async(
            "Investigate pod failure"
        )

        self.assertEqual(
            result.status,
            "timeout",
        )

        self.assertEqual(
            result.error_code,
            "RAG_TIMEOUT",
        )

        self.assertIsNone(result.context)

        self.assertEqual(
            result.retrieval_requests,
            1,
        )

    async def test_event_loop_remains_responsive(self):

        def slow_executor(query):

            time.sleep(0.3)

            return make_empty_retrieval(query)

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True
            ),
            retrieval_executor=slow_executor,
        )

        task = asyncio.create_task(
            service.retrieve_async(
                "Investigate pod failure"
            )
        )

        await asyncio.sleep(0.05)

        self.assertFalse(task.done())

        result = await task

        self.assertEqual(
            result.status,
            "no_results",
        )

    async def test_empty_query_rejected(self):

        executor = Mock()

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True
            ),
            retrieval_executor=executor,
        )

        with self.assertRaises(ValueError):

            await service.retrieve_async("   ")

        executor.assert_not_called()

    async def test_single_executor_invocation(self):

        executor = Mock(
            side_effect=make_empty_retrieval
        )

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True
            ),
            retrieval_executor=executor,
        )

        await service.retrieve_async(
            "  Investigate pod failure  "
        )

        executor.assert_called_once_with(
            "Investigate pod failure"
        )

    def test_continue_policy(self):

        service = AgentRAGService(
            settings=AgentRAGSettings(
                failure_mode="continue"
            )
        )

        for status in ("failed", "timeout"):

            service.enforce_failure_policy(
                AgentRAGResult(status=status)
            )

    def test_abort_policy(self):

        service = AgentRAGService(
            settings=AgentRAGSettings(
                failure_mode="abort"
            )
        )

        for status in ("failed", "timeout"):

            with self.subTest(status=status):

                with self.assertRaises(
                    RAGUnavailableError
                ):

                    service.enforce_failure_policy(
                        AgentRAGResult(status=status)
                    )

    def test_abort_policy_allows_no_results(self):

        service = AgentRAGService(
            settings=AgentRAGSettings(
                failure_mode="abort"
            )
        )

        service.enforce_failure_policy(
            AgentRAGResult(
                status="no_results"
            )
        )


if __name__ == "__main__":

    unittest.main()
