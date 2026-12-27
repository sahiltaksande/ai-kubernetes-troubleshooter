import math
import os

from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client import models

from rag.configuration.embedding_settings import (
    EmbeddingSettings,
    embedding_settings,
)

from rag.configuration.vector_store_settings import (
    VectorStoreSettings,
    vector_store_settings,
)

from rag.vector_store.payload import (
    INDEX_OWNER,
    EMBEDDING_PROFILE,
)


class VectorStoreError(RuntimeError):

    pass


PAYLOAD_INDEXES = {

    field: models.PayloadSchemaType.KEYWORD

    for field in (
        "runbook_id",
        "category",
        "incident_type",
        "section",
        "severity",
        "version",
        "tags",
        "related_alerts",
        "embedding_model",
    )
}


class QdrantVectorStore:

    def __init__(
        self,
        settings: VectorStoreSettings = vector_store_settings,
        embeddings: EmbeddingSettings = embedding_settings,
        *,
        client=None,
    ):

        self.settings = settings
        self.embeddings = embeddings

        self.collection_name = (
            settings.collection_name
        )

        self.owns_client = client is None

        if client is not None:

            self.client = client

        else:

            self.client = QdrantClient(
                url=settings.url,
                timeout=settings.timeout_seconds,
                api_key=os.getenv("QDRANT_API_KEY") or None,
                prefer_grpc=False,
            )

    def ensure_collection(self):

        try:

            exists = self.client.collection_exists(
                collection_name=self.collection_name,
            )

            created = False

            if not exists:

                created = self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=models.VectorParams(
                        size=self.embeddings.dimensions,
                        distance=models.Distance.COSINE,
                    ),
                )

            info = self.client.get_collection(
                collection_name=self.collection_name,
            )

            vectors = info.config.params.vectors

            if not isinstance(
                vectors,
                models.VectorParams,
            ):

                raise VectorStoreError(
                    "Unexpected collection vector configuration."
                )

            if vectors.size != self.embeddings.dimensions:

                raise VectorStoreError(
                    "Collection dimensions do not match "
                    "embedding configuration."
                )

            if vectors.distance != models.Distance.COSINE:

                raise VectorStoreError(
                    "Collection distance metric is incompatible."
                )

            return {
                "collection": self.collection_name,
                "created": created,
                "dimensions": vectors.size,
                "distance": vectors.distance.value,
                "points_count": info.points_count,
            }

        except VectorStoreError:

            raise

        except Exception:

            raise VectorStoreError(
                "Unable to initialize Qdrant collection."
            ) from None

    def ensure_payload_indexes(self):

        try:

            info = self.client.get_collection(
                collection_name=self.collection_name,
            )

            existing = info.payload_schema or {}

            created = []
            skipped = []

            for field, schema in PAYLOAD_INDEXES.items():

                if field in existing:

                    if existing[field].data_type != schema:

                        raise VectorStoreError(
                            f"Incompatible payload index: {field}"
                        )

                    skipped.append(field)

                    continue

                self.client.create_payload_index(
                    collection_name=self.collection_name,
                    field_name=field,
                    field_schema=schema,
                    wait=True,
                )

                created.append(field)

            return {
                "created": created,
                "skipped": skipped,
                "total": len(PAYLOAD_INDEXES),
            }

        except VectorStoreError:

            raise

        except Exception:

            raise VectorStoreError(
                "Unable to initialize Qdrant payload indexes."
            ) from None

    def count_points(self):

        try:

            result = self.client.count(
                collection_name=self.collection_name,
                exact=True,
            )

            return result.count

        except Exception:

            raise VectorStoreError(
                "Unable to count collection points."
            ) from None

    def validate_payload(self, payload):

        expected = {
            "index_owner": INDEX_OWNER,
            "embedding_provider": "gemini",
            "embedding_model": self.embeddings.model_id,
            "embedding_dimensions": self.embeddings.dimensions,
            "embedding_profile": EMBEDDING_PROFILE,
        }

        for field, value in expected.items():

            if payload.get(field) != value:

                raise VectorStoreError(
                    f"Incompatible stored payload: {field}. "
                    "Use a separate collection or explicit migration."
                )

    def list_existing_points(self):

        existing = {}

        offset = None

        try:

            while True:

                records, next_offset = self.client.scroll(
                    collection_name=self.collection_name,
                    limit=100,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )

                for record in records:

                    payload = record.payload or {}

                    self.validate_payload(payload)

                    point_id = str(record.id)

                    if str(UUID(point_id)) != point_id:

                        raise VectorStoreError(
                            "Invalid stored point identity."
                        )

                    if payload.get("chunk_id") != point_id:

                        raise VectorStoreError(
                            "Stored chunk identity mismatch."
                        )

                    if point_id in existing:

                        raise VectorStoreError(
                            "Duplicate stored point identity."
                        )

                    existing[point_id] = payload

                if next_offset is None:

                    break

                if next_offset == offset:

                    raise VectorStoreError(
                        "Qdrant pagination did not advance."
                    )

                offset = next_offset

            return existing

        except VectorStoreError:

            raise

        except Exception:

            raise VectorStoreError(
                "Unable to read existing Qdrant points."
            ) from None

    def upsert_points(self, points):

        if not points:

            return

        if len(points) > self.settings.upsert_batch_size:

            raise VectorStoreError(
                "Upsert batch exceeds configured limit."
            )

        for point in points:

            self.validate_payload(point.payload or {})

            if point.payload.get("chunk_id") != str(point.id):

                raise VectorStoreError(
                    "Point identity mismatch."
                )

            vector = point.vector

            if (
                not isinstance(vector, list)
                or len(vector) != self.embeddings.dimensions
                or not all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    for value in vector
                )
                or not any(value != 0 for value in vector)
            ):

                raise VectorStoreError(
                    "Invalid vector for upsert."
                )

        try:

            result = self.client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True,
            )

            if result.status != models.UpdateStatus.COMPLETED:

                raise VectorStoreError(
                    "Qdrant upsert did not complete."
                )

        except VectorStoreError:

            raise

        except Exception:

            raise VectorStoreError(
                "Unable to upsert Qdrant points."
            ) from None

    def update_payload(self, point_id, payload):

        self.validate_payload(payload)

        if payload.get("chunk_id") != point_id:

            raise VectorStoreError(
                "Payload identity mismatch."
            )

        try:

            result = self.client.overwrite_payload(
                collection_name=self.collection_name,
                payload=payload,
                points=[point_id],
                wait=True,
            )

            if result.status != models.UpdateStatus.COMPLETED:

                raise VectorStoreError(
                    "Payload update did not complete."
                )

        except VectorStoreError:

            raise

        except Exception:

            raise VectorStoreError(
                "Unable to update Qdrant payload."
            ) from None

    def delete_points(self, point_ids):

        if not point_ids:

            return

        if len(point_ids) > self.settings.upsert_batch_size:

            raise VectorStoreError(
                "Delete batch exceeds configured limit."
            )

        try:

            for point_id in point_ids:

                UUID(point_id)

            result = self.client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.HasIdCondition(
                                has_id=point_ids,
                            ),
                            models.FieldCondition(
                                key="index_owner",
                                match=models.MatchValue(
                                    value=INDEX_OWNER,
                                ),
                            ),
                        ],
                    ),
                ),
                wait=True,
            )

            if result.status != models.UpdateStatus.COMPLETED:

                raise VectorStoreError(
                    "Qdrant deletion did not complete."
                )

        except VectorStoreError:

            raise

        except Exception:

            raise VectorStoreError(
                "Unable to delete stale Qdrant points."
            ) from None

    def close(self):

        if self.owns_client:

            self.client.close()

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):

        self.close()
