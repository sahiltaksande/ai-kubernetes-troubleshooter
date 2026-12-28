import hashlib
import time

from qdrant_client import models

from rag.ingestion.cost_accounting import (
    IndexingCostAccounting,
)

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.registry_validator import (
    validate_knowledge_base_registries,
)

from rag.ingestion.chunker import (
    chunk_documents,
)

from rag.ingestion.index_planner import (
    build_index_plan,
)

from rag.providers.gemini_provider import (
    GeminiEmbeddingProvider,
)

from rag.vector_store.qdrant_store import (
    QdrantVectorStore,
)


class IndexingError(RuntimeError):

    pass


def batches(items, size):

    for start in range(0, len(items), size):

        yield items[start:start + size]


class RunbookIndexer:

    def __init__(self, store, provider):

        self.store = store
        self.provider = provider

    def execute(
        self,
        chunks,
        *,
        allow_stale_deletion=False,
        progress=None,
    ):

        started = time.monotonic()

        chunks = list(chunks)

        if not chunks:

            raise IndexingError(
                "Cannot index an empty corpus."
            )

        settings = self.store.embeddings

        batch_size = (
            self.store.settings.upsert_batch_size
        )

        for chunk in chunks:

            actual_hash = hashlib.sha256(
                chunk.embedding_text.encode("utf-8")
            ).hexdigest()

            if actual_hash != chunk.content_hash:

                raise IndexingError(
                    "Chunk fingerprint mismatch."
                )

            if len(chunk.embedding_text) > settings.max_input_chars:

                raise IndexingError(
                    "Chunk exceeds embedding input limit."
                )

        self.store.ensure_collection()

        self.store.ensure_payload_indexes()

        existing = self.store.list_existing_points()

        plan = build_index_plan(
            chunks,
            existing,
            embedding_model=settings.model_id,
            dimensions=settings.dimensions,
        )

        if plan.stale and not allow_stale_deletion:

            raise IndexingError(
                "Stale points detected. "
                "Explicit deletion approval is required."
            )

        cost_accounting = IndexingCostAccounting()

        stats = {
            **plan.summary(),
            "embeddings_generated": 0,
            "embedding_api_attempts": 0,
            "embedding_latency_ms": 0.0,
            "points_upserted": 0,
            "payloads_updated": 0,
            "points_deleted": 0,
            "upsert_batches": 0,
        }

        def emit(message):

            if progress is not None:

                progress(message)

        emit(
            f"Indexing plan: {plan.summary()}"
        )

        pending = plan.new + plan.changed

        for batch in batches(pending, batch_size):

            points = []

            for item in batch:

                result = self.provider.embed(
                    item.chunk.embedding_text
                )

                if (
                    result.provider != "gemini"
                    or result.model != settings.model_id
                    or result.dimensions != settings.dimensions
                ):

                    raise IndexingError(
                        "Embedding result is incompatible."
                    )

                points.append(
                    models.PointStruct(
                        id=str(item.chunk.chunk_id),
                        vector=list(result.vector),
                        payload=item.payload,
                    )
                )

                cost_accounting.record(result)

                stats["embeddings_generated"] += 1

                stats["embedding_api_attempts"] += (
                    result.attempts
                )

                stats["embedding_latency_ms"] += (
                    result.latency_ms
                )

                emit(
                    "Generated embedding "
                    f"{stats['embeddings_generated']}"
                    f"/{len(pending)} "
                    f"| {item.chunk.metadata.id} "
                    f"| {item.chunk.section}"
                )

            self.store.upsert_points(points)

            stats["points_upserted"] += len(points)

            stats["upsert_batches"] += 1

            emit(
                f"Persisted batch of {len(points)} points."
            )

        for item in plan.metadata_only:

            self.store.update_payload(
                str(item.chunk.chunk_id),
                item.payload,
            )

            stats["payloads_updated"] += 1

        # Verify all desired points before deleting stale data.

        current = self.store.list_existing_points()

        desired_ids = {
            str(chunk.chunk_id)
            for chunk in chunks
        }

        from rag.vector_store.payload import (
            build_payload,
        )

        for chunk in chunks:

            expected = build_payload(
                chunk,
                embedding_model=settings.model_id,
                dimensions=settings.dimensions,
            )

            if current.get(str(chunk.chunk_id)) != expected:

                raise IndexingError(
                    "Pre-deletion verification failed."
                )

        # Delete only explicitly identified stale points.

        for batch in batches(plan.stale, batch_size):

            self.store.delete_points(
                list(batch)
            )

            stats["points_deleted"] += len(batch)

        final_points = self.store.list_existing_points()

        if set(final_points) != desired_ids:

            raise IndexingError(
                "Final collection identity verification failed."
            )

        for chunk in chunks:

            expected = build_payload(
                chunk,
                embedding_model=settings.model_id,
                dimensions=settings.dimensions,
            )

            if final_points[str(chunk.chunk_id)] != expected:

                raise IndexingError(
                    "Final payload verification failed."
                )

        stats["final_points"] = (
            self.store.count_points()
        )

        if stats["final_points"] != len(chunks):

            raise IndexingError(
                "Final collection count mismatch."
            )

        stats["embedding_latency_ms"] = round(
            stats["embedding_latency_ms"],
            2,
        )

        stats["duration_seconds"] = round(
            time.monotonic() - started,
            3,
        )

        stats["embedding_requests_avoided"] = (
            len(chunks)
            - stats["embeddings_generated"]
        )

        stats["embedding_reduction_percent"] = round(
            stats["embedding_requests_avoided"]
            / len(chunks)
            * 100,
            2,
        )

        stats["embedding_cost"] = (
            cost_accounting.summary()
        )

        stats["status"] = "completed"

        return stats


def index_knowledge_base(
    *,
    allow_stale_deletion=False,
    progress=None,
):

    documents = load_knowledge_base()

    validate_knowledge_base_registries(
        documents
    )

    chunks = chunk_documents(documents)

    with QdrantVectorStore() as store:

        with GeminiEmbeddingProvider() as provider:

            indexer = RunbookIndexer(
                store=store,
                provider=provider,
            )

            return indexer.execute(
                chunks,
                allow_stale_deletion=allow_stale_deletion,
                progress=progress,
            )
