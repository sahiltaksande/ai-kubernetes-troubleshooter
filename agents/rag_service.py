import asyncio
import time

from dataclasses import replace
from contextlib import ExitStack

from agents.observability.instrumentation import (
    safe_span,
    set_attributes,
    mark_success,
)

from agents.observability.rag_instrumentation import (
    TracedEmbeddingProvider,
    TracedVectorStore,
)

from agents.configuration.rag_settings import (
    AgentRAGSettings,
    agent_rag_settings,
)

from agents.rag_schemas import AgentRAGResult


class RAGUnavailableError(RuntimeError):

    pass


class AgentRAGService:

    def __init__(
        self,
        settings: AgentRAGSettings = agent_rag_settings,
        *,
        retrieval_executor=None,
    ):

        self.settings = settings

        self.retrieval_executor = (
            retrieval_executor
            if retrieval_executor is not None
            else self.execute_retrieval
        )

    def execute_retrieval(self, query: str):

        with safe_span("rag.dependencies") as span:

            from qdrant_client import models

            from rag.configuration.embedding_settings import (
                embedding_settings,
            )

            from rag.configuration.vector_store_settings import (
                vector_store_settings,
            )

            from rag.providers.gemini_provider import (
                GeminiEmbeddingProvider,
            )

            from rag.vector_store.qdrant_store import (
                QdrantVectorStore,
                VectorStoreError,
            )

            from rag.retrieval.retriever import (
                RunbookRetriever,
            )

            from rag.retrieval.context_builder import (
                RunbookContextBuilder,
            )

            mark_success(span)

        class ReadOnlyVectorStore(QdrantVectorStore):

            def ensure_collection(self):

                try:

                    info = self.client.get_collection(
                        collection_name=self.collection_name,
                    )

                    vectors = info.config.params.vectors

                    if not isinstance(
                        vectors,
                        models.VectorParams,
                    ):

                        raise VectorStoreError(
                            "Unexpected vector configuration."
                        )

                    if (
                        vectors.size
                        != self.embeddings.dimensions
                    ):

                        raise VectorStoreError(
                            "Embedding dimension mismatch."
                        )

                    if (
                        vectors.distance
                        != models.Distance.COSINE
                    ):

                        raise VectorStoreError(
                            "Incompatible similarity metric."
                        )

                    return {
                        "collection": self.collection_name,
                        "created": False,
                        "dimensions": vectors.size,
                        "distance": vectors.distance.value,
                        "points_count": info.points_count,
                    }

                except VectorStoreError:

                    raise

                except Exception:

                    raise VectorStoreError(
                        "Runbook collection is unavailable."
                    ) from None

        embedding_config = replace(
            embedding_settings,
            timeout_seconds=min(
                embedding_settings.timeout_seconds,
                self.settings.timeout_seconds,
            ),
            max_attempts=1,
        )

        vector_config = replace(
            vector_store_settings,
            timeout_seconds=min(
                vector_store_settings.timeout_seconds,
                self.settings.timeout_seconds,
            ),
        )

        resources = ExitStack()

        try:

            with safe_span("rag.client_initialization") as span:

                store = resources.enter_context(
                    ReadOnlyVectorStore(
                        settings=vector_config,
                        embeddings=embedding_config,
                    )
                )

                provider = resources.enter_context(
                    GeminiEmbeddingProvider(
                        settings=embedding_config,
                    )
                )

                retriever = RunbookRetriever(
                    store=TracedVectorStore(store),
                    provider=TracedEmbeddingProvider(provider),
                )

                mark_success(span)

            retrieval = retriever.retrieve(query)

            with safe_span("rag.context_build") as span:

                context = RunbookContextBuilder().build(
                    retrieval
                )

                set_attributes(span, {
                    "sre.rag.context_status":
                        context.status,
                    "sre.rag.included_chunks":
                        context.metrics.included_chunks,
                    "sre.rag.context_characters":
                        context.metrics.context_characters,
                    "sre.rag.estimated_context_tokens":
                        context.metrics.estimated_tokens,
                })

                mark_success(span)

            return retrieval, context

        finally:

            with safe_span("rag.client_cleanup") as span:

                resources.close()

                mark_success(span)

    def retrieve(self, query: str) -> AgentRAGResult:

        if not self.settings.enabled:

            return AgentRAGResult(
                status="disabled",
            )

        if (
            not isinstance(query, str)
            or not query.strip()
        ):

            raise ValueError(
                "RAG query must be nonempty text."
            )

        started = time.perf_counter()

        try:

            retrieval, context = (
                self.retrieval_executor(
                    query.strip()
                )
            )

            return AgentRAGResult(
                status=context.status,
                context=context,
                retrieval_metrics=retrieval.metrics,
                retrieval_requests=1,
                latency_ms=round(
                    (
                        time.perf_counter() - started
                    ) * 1000,
                    2,
                ),
                limitations=list(
                    context.limitations
                ),
            )

        except Exception:

            return AgentRAGResult(
                status="failed",
                retrieval_requests=1,
                latency_ms=round(
                    (
                        time.perf_counter() - started
                    ) * 1000,
                    2,
                ),
                error_code="RAG_RETRIEVAL_FAILED",
                limitations=[
                    "Operational runbook retrieval failed. "
                    "Runbook guidance is unavailable."
                ],
            )

    async def retrieve_async(
        self,
        query: str,
    ) -> AgentRAGResult:

        if not self.settings.enabled:

            return AgentRAGResult(
                status="disabled",
            )

        if (
            not isinstance(query, str)
            or not query.strip()
        ):

            raise ValueError(
                "RAG query must be nonempty text."
            )

        started = time.perf_counter()

        try:

            result = await asyncio.wait_for(
                asyncio.to_thread(
                    self.retrieve,
                    query,
                ),
                timeout=self.settings.timeout_seconds,
            )

        except TimeoutError:

            result = AgentRAGResult(
                status="timeout",
                retrieval_requests=1,
                latency_ms=round(
                    (
                        time.perf_counter() - started
                    ) * 1000,
                    2,
                ),
                error_code="RAG_TIMEOUT",
                limitations=[
                    "Runbook retrieval exceeded its "
                    "waiting budget. Retrieved guidance "
                    "is unavailable."
                ],
            )

        return result

    def enforce_failure_policy(
        self,
        result: AgentRAGResult,
    ) -> None:

        if (
            self.settings.failure_mode == "abort"
            and result.status in ("failed", "timeout")
        ):

            raise RAGUnavailableError(
                "Required runbook retrieval is unavailable."
            )
