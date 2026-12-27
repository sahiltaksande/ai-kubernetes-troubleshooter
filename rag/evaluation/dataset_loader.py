import json

from pathlib import Path

from rag.evaluation.schemas import EvaluationDataset

from rag.ingestion.document_loader import load_knowledge_base

from rag.ingestion.chunker import chunk_documents


DEFAULT_DATASET_PATH = (
    Path(__file__).resolve().parent
    / "datasets"
    / "retrieval_cases.json"
)


class DatasetValidationError(ValueError):

    pass


def load_evaluation_dataset(
    path=DEFAULT_DATASET_PATH,
):

    try:

        raw = json.loads(
            Path(path).read_text(encoding="utf-8")
        )

        dataset = EvaluationDataset.model_validate(raw)

    except (OSError, ValueError) as error:

        raise DatasetValidationError(
            "Evaluation dataset loading failed."
        ) from error

    chunks = chunk_documents(
        load_knowledge_base()
    )

    available_runbooks = {
        chunk.metadata.id
        for chunk in chunks
    }

    available_pairs = {
        (chunk.metadata.id, chunk.section)
        for chunk in chunks
    }

    for case in dataset.cases:

        unknown = (
            set(case.expected_runbooks)
            - available_runbooks
        )

        if unknown:

            raise DatasetValidationError(
                f"{case.id}: Unknown runbooks: "
                f"{sorted(unknown)}"
            )

        for runbook_id in case.expected_runbooks:

            for section in case.expected_sections:

                if (runbook_id, section) not in available_pairs:

                    raise DatasetValidationError(
                        f"{case.id}: Section {section} "
                        f"not found in {runbook_id}."
                    )

    return dataset
