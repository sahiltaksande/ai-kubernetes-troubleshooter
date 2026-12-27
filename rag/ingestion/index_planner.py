from dataclasses import dataclass

from rag.ingestion.chunk_schema import RunbookChunk

from rag.vector_store.payload import (
    build_payload,
)


@dataclass(frozen=True)
class PlannedChunk:

    chunk: RunbookChunk

    payload: dict


@dataclass(frozen=True)
class IndexPlan:

    new: tuple[PlannedChunk, ...]

    changed: tuple[PlannedChunk, ...]

    metadata_only: tuple[PlannedChunk, ...]

    unchanged: tuple[str, ...]

    stale: tuple[str, ...]

    def summary(self):

        return {
            "new_chunks": len(self.new),
            "changed_chunks": len(self.changed),
            "metadata_only_updates": len(
                self.metadata_only
            ),
            "unchanged_chunks": len(
                self.unchanged
            ),
            "stale_points": len(self.stale),
            "required_embeddings": (
                len(self.new)
                + len(self.changed)
            ),
        }


def build_index_plan(
    chunks,
    existing_points,
    *,
    embedding_model,
    dimensions,
):

    chunks = list(chunks)

    if not chunks:

        raise ValueError(
            "Refusing to index an empty knowledge base."
        )

    new = []
    changed = []
    metadata_only = []
    unchanged = []

    current_ids = set()

    for chunk in chunks:

        point_id = str(chunk.chunk_id)

        if point_id in current_ids:

            raise ValueError(
                "Duplicate chunk identity in indexing input."
            )

        current_ids.add(point_id)

        payload = build_payload(
            chunk,
            embedding_model=embedding_model,
            dimensions=dimensions,
        )

        planned = PlannedChunk(
            chunk=chunk,
            payload=payload,
        )

        previous = existing_points.get(point_id)

        if previous is None:

            new.append(planned)

        elif (
            previous.get("content_hash")
            != payload["content_hash"]
        ):

            changed.append(planned)

        elif previous != payload:

            metadata_only.append(planned)

        else:

            unchanged.append(point_id)

    stale = sorted(
        set(existing_points) - current_ids
    )

    return IndexPlan(
        new=tuple(new),
        changed=tuple(changed),
        metadata_only=tuple(metadata_only),
        unchanged=tuple(unchanged),
        stale=tuple(stale),
    )
