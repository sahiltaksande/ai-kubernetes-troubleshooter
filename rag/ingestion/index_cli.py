import argparse
import json
import sys

from rag.ingestion.indexer import (
    index_knowledge_base,
    IndexingError,
)

from rag.providers.base import (
    EmbeddingError,
)

from rag.vector_store.qdrant_store import (
    VectorStoreError,
)


def main():

    parser = argparse.ArgumentParser(
        description="Incrementally index SRE runbooks."
    )

    parser.add_argument(
        "--allow-stale-deletion",
        action="store_true",
        help="Explicitly authorize stale point removal.",
    )

    args = parser.parse_args()

    print("=" * 60)
    print("SRE KNOWLEDGE BASE INDEXER")
    print("=" * 60)

    try:

        result = index_knowledge_base(
            allow_stale_deletion=(
                args.allow_stale_deletion
            ),
            progress=lambda message: print(
                message,
                flush=True,
            ),
        )

    except (
        IndexingError,
        EmbeddingError,
        VectorStoreError,
        ValueError,
    ) as exc:

        print(
            f"\nIndexing failed: {type(exc).__name__}",
            file=sys.stderr,
        )

        if isinstance(
            exc,
            (IndexingError, VectorStoreError),
        ):

            print(
                str(exc),
                file=sys.stderr,
            )

        return 1

    except Exception as exc:

        print(
            f"\nUnexpected indexing failure: "
            f"{type(exc).__name__}",
            file=sys.stderr,
        )

        return 1

    print("\n" + "=" * 60)
    print("INDEXING SUMMARY")
    print("=" * 60)

    print(
        json.dumps(
            result,
            indent=4,
        )
    )

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
