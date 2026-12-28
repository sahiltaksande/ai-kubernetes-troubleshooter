import math
import time

from qdrant_client import models

from rag.providers.embedding_cost import (
    estimate_embedding_cost,
)

from rag.configuration.retrieval_settings import (
    retrieval_settings,
)

from rag.retrieval.schemas import (
    RetrievalFilters,
    RetrievedChunk,
    RetrievalMetrics,
    RetrievalResult,
)

from rag.vector_store.payload import (
    INDEX_OWNER,
    EMBEDDING_PROFILE,
    PAYLOAD_SCHEMA_VERSION,
)


class RetrievalError(RuntimeError):

    pass


class RunbookRetriever:

    def __init__(
        self,
        store,
        provider,
        settings=retrieval_settings,
    ):

        self.store = store

        self.provider = provider

        self.settings = settings

    def build_filter(self, filters):

        required = {
            "index_owner": INDEX_OWNER,
            "embedding_provider": "gemini",
            "embedding_model": (
                self.store.embeddings.model_id
            ),
            "embedding_dimensions": (
                self.store.embeddings.dimensions
            ),
            "embedding_profile": EMBEDDING_PROFILE,
            "payload_schema_version": PAYLOAD_SCHEMA_VERSION,
        }

        required.update(
            filters.model_dump(exclude_none=True)
        )

        return models.Filter(
            must=[
                models.FieldCondition(
                    key=key,
                    match=models.MatchValue(
                        value=value,
                    ),
                )
                for key, value in required.items()
            ]
        )

    def retrieve(
        self,
        query,
        *,
        top_k=None,
        filters=None,
        score_threshold=None,
    ):

        started = time.monotonic()

        if not isinstance(query, str):

            raise RetrievalError(
                "Query must be a string."
            )

        query = query.strip()

        if not query:

            raise RetrievalError(
                "Query cannot be empty."
            )

        query_limit = min(
            self.settings.max_query_chars,
            self.store.embeddings.max_input_chars,
        )

        if len(query) > query_limit:

            raise RetrievalError(
                "Query exceeds configured input limit."
            )

        if top_k is None:

            top_k = self.store.settings.default_top_k

        if (
            type(top_k) is not int
            or not 1 <= top_k <= self.store.settings.max_top_k
        ):

            raise RetrievalError(
                "Invalid Top-K value."
            )

        if score_threshold is None:

            score_threshold = self.settings.score_threshold

        if (
            isinstance(score_threshold, bool)
            or not isinstance(score_threshold, (int, float))
            or not math.isfinite(score_threshold)
            or not 0 <= score_threshold <= 1
        ):

            raise RetrievalError(
                "Invalid similarity threshold."
            )

        if filters is None:

            filters = RetrievalFilters()

        if not isinstance(filters, RetrievalFilters):

            raise RetrievalError(
                "Invalid retrieval filters."
            )

        self.store.ensure_collection()

        embedding = self.provider.embed(query)

        expected = self.store.embeddings

        if (
            embedding.provider != "gemini"
            or embedding.model != expected.model_id
            or embedding.dimensions != expected.dimensions
            or len(embedding.vector) != expected.dimensions
        ):

            raise RetrievalError(
                "Incompatible query embedding."
            )

        if not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in embedding.vector
        ):

            raise RetrievalError(
                "Invalid query vector."
            )

        if not any(embedding.vector):

            raise RetrievalError(
                "Query vector cannot be zero."
            )

        search_started = time.monotonic()

        try:

            response = self.store.client.query_points(
                collection_name=self.store.collection_name,
                query=list(embedding.vector),
                query_filter=self.build_filter(filters),
                limit=top_k,
                score_threshold=float(score_threshold),
                with_payload=True,
                with_vectors=False,
            )

        except Exception:

            raise RetrievalError(
                "Qdrant semantic search failed."
            ) from None

        search_latency_ms = (
            time.monotonic() - search_started
        ) * 1000

        chunks = []

        try:

            for point in response.points:

                payload = point.payload or {}

                self.store.validate_payload(payload)

                if payload.get("chunk_id") != str(point.id):

                    raise RetrievalError(
                        "Retrieved chunk identity mismatch."
                    )

                score = float(point.score)

                if (
                    not math.isfinite(score)
                    or not -1.000001 <= score <= 1.000001
                ):

                    raise RetrievalError(
                        "Invalid retrieval score."
                    )

                score = min(1.0, max(-1.0, score))

                chunks.append(
                    RetrievedChunk(
                        chunk_id=str(point.id),
                        runbook_id=payload["runbook_id"],
                        title=payload["title"],
                        version=payload["version"],
                        category=payload["category"],
                        incident_type=payload["incident_type"],
                        severity=payload["severity"],
                        section=payload["section"],
                        source=payload["source"],
                        content=payload["content"],
                        score=score,
                        diagnostic_tools=payload["diagnostic_tools"],
                        approval_required=payload["approval_required"],
                    )
                )

        except RetrievalError:

            raise

        except Exception:

            raise RetrievalError(
                "Retrieved payload validation failed."
            ) from None

        chunks.sort(
            key=lambda chunk: (
                -chunk.score,
                chunk.chunk_id,
            )
        )

        metrics = RetrievalMetrics(
            embedding_requests=1,
            embedding_api_attempts=embedding.attempts,

            embedding_input_tokens=embedding.input_tokens,

            estimated_embedding_cost_usd=estimate_embedding_cost(
                provider=embedding.provider,
                model=embedding.model,
                input_tokens=embedding.input_tokens,
                attempts=embedding.attempts,
            ),
            embedding_latency_ms=round(
                embedding.latency_ms,
                2,
            ),
            search_latency_ms=round(
                search_latency_ms,
                2,
            ),
            total_latency_ms=round(
                (time.monotonic() - started) * 1000,
                2,
            ),
            requested_top_k=top_k,
            returned_chunks=len(chunks),
            score_threshold=float(score_threshold),
        )

        return RetrievalResult(
            status=(
                "completed"
                if chunks
                else "no_results"
            ),
            query=query,
            filters=filters,
            chunks=chunks,
            metrics=metrics,
        )
