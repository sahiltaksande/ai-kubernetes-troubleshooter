import json
import tempfile
import unittest

from pathlib import Path

from pydantic import ValidationError

from rag.evaluation.schemas import (
    EvaluationCase,
    EvaluationDataset,
)

from rag.evaluation.dataset_loader import (
    DatasetValidationError,
    load_evaluation_dataset,
)

from rag.evaluation.metrics import (
    evaluate_retrieval,
    aggregate_metrics,
)

from rag.evaluation.evaluator import (
    EvaluationError,
    RetrievalEvaluator,
)

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.chunker import chunk_documents

from rag.retrieval.schemas import (
    RetrievedChunk,
    RetrievalResult,
    RetrievalFilters,
    RetrievalMetrics,
)


class EvaluationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.dataset = load_evaluation_dataset()

        cls.corpus = chunk_documents(
            load_knowledge_base()
        )

        cls.cases = {
            case.id: case
            for case in cls.dataset.cases
        }

    def make_chunks(
        self,
        runbook_id,
        count=5,
        score=0.85,
    ):

        return [
            RetrievedChunk(
                chunk_id=str(chunk.chunk_id),
                runbook_id=chunk.metadata.id,
                title=chunk.metadata.title,
                version=chunk.metadata.version,
                category=chunk.metadata.category,
                incident_type=chunk.metadata.incident_type,
                severity=chunk.metadata.severity,
                section=chunk.section,
                source=chunk.source,
                content=chunk.content,
                score=score,
                diagnostic_tools=(
                    chunk.metadata.diagnostic_tools
                ),
                approval_required=True,
            )
            for chunk in self.corpus
            if chunk.metadata.id == runbook_id
        ][:count]

    def evaluate(
        self,
        case_id,
        chunks,
        top_k=5,
    ):

        return evaluate_retrieval(
            self.cases[case_id],
            chunks,
            self.corpus,
            top_k=top_k,
        )

    def test_development_dataset_size(self):

        self.assertEqual(
            len(self.dataset.cases),
            30,
        )

    def test_validation_dataset_size(self):

        dataset = load_evaluation_dataset(
            Path(
                "rag/evaluation/datasets/"
                "validation_cases.json"
            )
        )

        self.assertEqual(
            len(dataset.cases),
            15,
        )

    def test_duplicate_case_ids_rejected(self):

        case = self.cases["Q005"]

        with self.assertRaises(ValidationError):

            EvaluationDataset(
                dataset_version="1.0.0",
                cases=[case, case],
            )

    def test_duplicate_queries_rejected(self):

        case = self.cases["Q005"]

        data = case.model_dump()

        data["id"] = "Q999"

        duplicate = EvaluationCase.model_validate(
            data
        )

        with self.assertRaises(ValidationError):

            EvaluationDataset(
                dataset_version="1.0.0",
                cases=[case, duplicate],
            )

    def test_invalid_out_of_domain_labels(self):

        data = self.cases["Q026"].model_dump()

        data["expected_runbooks"] = ["RB-003"]

        with self.assertRaises(ValidationError):

            EvaluationCase.model_validate(data)

    def test_missing_in_domain_labels(self):

        data = self.cases["Q005"].model_dump()

        data["expected_runbooks"] = []

        with self.assertRaises(ValidationError):

            EvaluationCase.model_validate(data)

    def test_duplicate_runbook_labels(self):

        data = self.cases["Q005"].model_dump()

        data["expected_runbooks"] = [
            "RB-003",
            "RB-003",
        ]

        with self.assertRaises(ValidationError):

            EvaluationCase.model_validate(data)

    def test_unknown_runbook_rejected(self):

        data = self.dataset.model_dump()

        data["cases"][0]["expected_runbooks"] = [
            "RB-999"
        ]

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "dataset.json"

            path.write_text(
                json.dumps(data),
                encoding="utf-8",
            )

            with self.assertRaises(
                DatasetValidationError
            ):

                load_evaluation_dataset(path)

    def test_unknown_section_rejected(self):

        data = self.dataset.model_dump()

        data["cases"][0]["expected_sections"] = [
            "Nonexistent Section"
        ]

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "dataset.json"

            path.write_text(
                json.dumps(data),
                encoding="utf-8",
            )

            with self.assertRaises(
                DatasetValidationError
            ):

                load_evaluation_dataset(path)

    def test_perfect_precision(self):

        result = self.evaluate(
            "Q005",
            self.make_chunks("RB-003"),
        )

        self.assertEqual(
            result["precision_at_k"],
            1.0,
        )

    def test_chunk_recall(self):

        result = self.evaluate(
            "Q005",
            self.make_chunks("RB-003"),
        )

        self.assertAlmostEqual(
            result["recall_at_k"],
            5 / 9,
        )

    def test_partial_precision(self):

        result = self.evaluate(
            "Q005",
            self.make_chunks("RB-003", count=2),
        )

        self.assertAlmostEqual(
            result["precision_at_k"],
            0.4,
        )

    def test_reciprocal_rank(self):

        chunks = (
            self.make_chunks("RB-001", count=2)
            + self.make_chunks("RB-003", count=3)
        )

        result = self.evaluate(
            "Q005",
            chunks,
        )

        self.assertAlmostEqual(
            result["reciprocal_rank"],
            1 / 3,
        )

        self.assertEqual(
            result["top_1_accuracy"],
            0,
        )

    def test_multi_runbook_coverage(self):

        result = self.evaluate(
            "Q022",
            self.make_chunks("RB-003"),
        )

        self.assertEqual(
            result["runbook_coverage"],
            0.5,
        )

    def test_complete_runbook_coverage(self):

        chunks = (
            self.make_chunks("RB-003", count=2)
            + self.make_chunks("RB-002", count=3)
        )

        result = self.evaluate(
            "Q022",
            chunks,
        )

        self.assertEqual(
            result["runbook_coverage"],
            1.0,
        )

    def test_empty_retrieval(self):

        result = self.evaluate("Q005", [])

        self.assertEqual(result["hit"], 0)

        self.assertEqual(
            result["precision_at_k"],
            0.0,
        )

        self.assertEqual(
            result["reciprocal_rank"],
            0.0,
        )

    def test_out_of_domain_rejection(self):

        result = self.evaluate("Q026", [])

        self.assertEqual(
            result["correct_rejection"],
            1,
        )

    def test_out_of_domain_false_positive(self):

        result = self.evaluate(
            "Q026",
            self.make_chunks("RB-003"),
        )

        self.assertEqual(
            result["false_positive"],
            1,
        )

    def test_duplicate_retrieved_chunks(self):

        chunk = self.make_chunks(
            "RB-003",
            count=1,
        )[0]

        with self.assertRaises(ValueError):

            self.evaluate(
                "Q005",
                [chunk, chunk],
            )

    def test_invalid_top_k(self):

        with self.assertRaises(ValueError):

            self.evaluate(
                "Q005",
                [],
                top_k=0,
            )

    def test_empty_aggregation(self):

        with self.assertRaises(ValueError):

            aggregate_metrics([])

    def test_aggregate_domain_separation(self):

        results = [
            self.evaluate(
                "Q005",
                self.make_chunks("RB-003"),
            ),
            self.evaluate("Q026", []),
        ]

        summary = aggregate_metrics(results)

        self.assertEqual(
            summary["in_domain_cases"],
            1,
        )

        self.assertEqual(
            summary["out_of_domain_cases"],
            1,
        )

        self.assertEqual(
            summary["top_1_accuracy"],
            1.0,
        )

        self.assertEqual(
            summary["out_of_domain_rejection_rate"],
            1.0,
        )

    def make_candidate_data(self):

        records = []

        for case_id, score in [
            ("Q005", 0.85),
            ("Q026", 0.55),
        ]:

            case = self.cases[case_id]

            chunks = self.make_chunks(
                "RB-003",
                score=score,
            )

            retrieval = RetrievalResult(
                status="completed",
                query=case.query,
                filters=RetrievalFilters(),
                chunks=chunks,
                metrics=RetrievalMetrics(
                    embedding_requests=1,
                    embedding_api_attempts=1,
                    embedding_latency_ms=100.0,
                    search_latency_ms=10.0,
                    total_latency_ms=120.0,
                    requested_top_k=20,
                    returned_chunks=len(chunks),
                    score_threshold=0.0,
                ),
            )

            records.append({
                "case": case.model_dump(mode="json"),
                "retrieval": retrieval.model_dump(
                    mode="json"
                ),
            })

        return {
            "dataset_version": "1.0.0",
            "candidate_top_k": 20,
            "embedding_model": "test-model",
            "embedding_dimensions": 768,
            "collection": "test-collection",
            "records": records,
        }

    def test_candidate_replay_threshold(self):

        evaluator = RetrievalEvaluator(
            retriever=None,
            corpus_chunks=self.corpus,
        )

        report = evaluator.evaluate_candidates(
            self.make_candidate_data(),
            top_k=5,
            score_threshold=0.60,
        )

        self.assertEqual(
            report["summary"]["hit_rate"],
            1.0,
        )

        self.assertEqual(
            report["summary"][
                "out_of_domain_rejection_rate"
            ],
            1.0,
        )

    def test_candidate_replay_top_k(self):

        evaluator = RetrievalEvaluator(
            retriever=None,
            corpus_chunks=self.corpus,
        )

        report = evaluator.evaluate_candidates(
            self.make_candidate_data(),
            top_k=3,
            score_threshold=0.60,
        )

        self.assertEqual(
            report["cases"][0]["returned_chunks"],
            3,
        )

    def test_candidate_replay_invalid_top_k(self):

        evaluator = RetrievalEvaluator(
            retriever=None,
            corpus_chunks=self.corpus,
        )

        with self.assertRaises(EvaluationError):

            evaluator.evaluate_candidates(
                self.make_candidate_data(),
                top_k=21,
            )

    def test_candidate_replay_invalid_threshold(self):

        evaluator = RetrievalEvaluator(
            retriever=None,
            corpus_chunks=self.corpus,
        )

        with self.assertRaises(EvaluationError):

            evaluator.evaluate_candidates(
                self.make_candidate_data(),
                score_threshold=1.5,
            )

    def test_candidate_replay_context_metrics(self):

        evaluator = RetrievalEvaluator(
            retriever=None,
            corpus_chunks=self.corpus,
        )

        report = evaluator.evaluate_candidates(
            self.make_candidate_data(),
            top_k=5,
            score_threshold=0.60,
        )

        first = report["cases"][0]

        self.assertGreater(
            first["context_characters"],
            0,
        )

        self.assertGreater(
            first["estimated_context_tokens"],
            0,
        )

        self.assertEqual(
            report["cases"][1][
                "included_context_chunks"
            ],
            0,
        )


if __name__ == "__main__":

    unittest.main()
