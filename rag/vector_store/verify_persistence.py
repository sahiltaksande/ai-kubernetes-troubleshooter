import hashlib
import json

from rag.vector_store.qdrant_store import (
    QdrantVectorStore,
)


def collection_fingerprint():

    points = []

    with QdrantVectorStore() as store:

        offset = None

        while True:

            records, offset = store.client.scroll(
                collection_name=store.collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=True,
            )

            for record in records:

                points.append({
                    "id": str(record.id),
                    "vector": record.vector,
                    "payload": record.payload,
                })

            if offset is None:
                break

        points.sort(
            key=lambda point: point["id"]
        )

        serialized = json.dumps(
            points,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )

        return {
            "collection": store.collection_name,
            "points": len(points),
            "fingerprint": hashlib.sha256(
                serialized.encode("utf-8")
            ).hexdigest(),
        }


if __name__ == "__main__":

    print(
        json.dumps(
            collection_fingerprint(),
            indent=4,
        )
    )
