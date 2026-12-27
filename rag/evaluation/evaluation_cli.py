import argparse
import json

from pathlib import Path

from rag.evaluation.dataset_loader import (
    load_evaluation_dataset,
)

from rag.evaluation.evaluator import (
    RetrievalEvaluator,
)

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.chunker import (
    chunk_documents,
)

from rag.ingestion.index_planner import (
    build_index_plan,
)

from rag.vector_store.qdrant_store import (
    QdrantVectorStore,
)

from rag.providers.gemini_provider import (
    GeminiEmbeddingProvider,
)

from rag.retrieval.retriever import (
    RunbookRetriever,
)


OUTPUT_DIR = Path(".local/rag/evaluation")

CANDIDATE_PATH = OUTPUT_DIR / "candidates.json"


def write_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        ) + "\n",
        encoding="utf-8",
    )

    temporary.replace(path)


def main():

    parser = argparse.ArgumentParser(
        description="SRE runbook retrieval evaluation"
    )

    parser.add_argument(
        "--mode",
        choices=["live", "replay"],
        default="live",
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=5,
    )

    parser.add_argument(
        "--score-threshold",
        type=float,
        default=0.50,
    )

    parser.add_argument(
        "--candidate-top-k",
        type=int,
        default=20,
    )

    args = parser.parse_args()

    if not 1 <= args.top_k <= args.candidate_top_k <= 20:

        parser.error("Invalid Top-K configuration.")

    if not 0 <= args.score_threshold <= 1:

        parser.error("Invalid score threshold.")

    dataset = load_evaluation_dataset()

    corpus = chunk_documents(
        load_knowledge_base()
    )

    print("=" * 65)
    print("SRE RAG RETRIEVAL EVALUATION")
    print("=" * 65)

    print("Mode:", args.mode)
    print("Dataset version:", dataset.dataset_version)
    print("Evaluation cases:", len(dataset.cases))
    print("Corpus chunks:", len(corpus))
    print("Top-K:", args.top_k)
    print("Score threshold:", args.score_threshold)

    if args.mode == "live":

        with QdrantVectorStore() as store:

            store.ensure_collection()

            existing = store.list_existing_points()

            plan = build_index_plan(
                corpus,
                existing,
                embedding_model=store.embeddings.model_id,
                dimensions=store.embeddings.dimensions,
            )

            if len(plan.unchanged) != len(corpus) or plan.stale:

                raise RuntimeError(
                    "Vector collection does not match "
                    "the current knowledge base."
                )

            with GeminiEmbeddingProvider() as provider:

                retriever = RunbookRetriever(
                    store=store,
                    provider=provider,
                )

                evaluator = RetrievalEvaluator(
                    retriever=retriever,
                    corpus_chunks=corpus,
                )

                candidates = evaluator.collect_candidates(
                    dataset,
                    candidate_top_k=args.candidate_top_k,
                    progress=lambda message: print(
                        message,
                        flush=True,
                    ),
                )

                candidates["corpus_fingerprints"] = {
                    str(chunk.chunk_id): {
                        "content_hash": chunk.content_hash,
                        "document_hash": chunk.document_hash,
                    }
                    for chunk in corpus
                }

                write_json(
                    CANDIDATE_PATH,
                    candidates,
                )

    else:

        candidates = json.loads(
            CANDIDATE_PATH.read_text(
                encoding="utf-8"
            )
        )

        expected_cases = [
            case.model_dump(mode="json")
            for case in dataset.cases
        ]

        cached_cases = [
            record["case"]
            for record in candidates["records"]
        ]

        if (
            candidates["dataset_version"]
            != dataset.dataset_version
            or cached_cases != expected_cases
        ):

            raise RuntimeError(
                "Cached evaluation dataset is outdated."
            )

        current_fingerprints = {
            str(chunk.chunk_id): {
                "content_hash": chunk.content_hash,
                "document_hash": chunk.document_hash,
            }
            for chunk in corpus
        }

        if (
            candidates["corpus_fingerprints"]
            != current_fingerprints
        ):

            raise RuntimeError(
                "Cached evaluation corpus is outdated."
            )

        evaluator = RetrievalEvaluator(
            retriever=None,
            corpus_chunks=corpus,
        )

    report = evaluator.evaluate_candidates(
        candidates,
        top_k=args.top_k,
        score_threshold=args.score_threshold,
    )

    report["execution_mode"] = args.mode

    report["additional_embedding_requests"] = (
        report["summary"]["total_embedding_requests"]
        if args.mode == "live"
        else 0
    )

    threshold_name = (
        str(args.score_threshold).replace(".", "_")
    )

    report_path = (
        OUTPUT_DIR
        / f"report_k{args.top_k}_threshold{threshold_name}.json"
    )

    write_json(
        report_path,
        report,
    )

    print("\n" + "=" * 65)
    print("EVALUATION SUMMARY")
    print("=" * 65)

    print(
        json.dumps(
            report["summary"],
            indent=4,
        )
    )

    print("\nCandidate cache:", CANDIDATE_PATH)
    print("Evaluation report:", report_path)

    print(
        "Additional embedding requests:",
        report["additional_embedding_requests"],
    )

    print("\nEvaluation completed successfully.")

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
