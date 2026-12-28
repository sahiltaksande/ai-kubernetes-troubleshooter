import json

from pathlib import Path

from agents.evaluation.schemas import (
    EvaluationDataset,
    EvaluationCase,
)


DATASET_DIRECTORY = (
    Path(__file__).resolve().parent / "datasets"
)

MAX_DATASET_BYTES = 2 * 1024 * 1024


class DatasetError(ValueError):

    pass


def load_dataset(path: str | Path) -> EvaluationDataset:

    path = Path(path)

    try:

        with path.open("rb") as file:

            raw = file.read(MAX_DATASET_BYTES + 1)

        if len(raw) > MAX_DATASET_BYTES:

            raise DatasetError(
                "Evaluation dataset exceeds size limit."
            )

        data = json.loads(raw.decode("utf-8"))

        return EvaluationDataset.model_validate(data)

    except DatasetError:

        raise

    except Exception as error:

        raise DatasetError(
            "Unable to load valid evaluation dataset."
        ) from error


def load_builtin_dataset(
    split: str,
) -> EvaluationDataset:

    if split not in {"development", "validation"}:

        raise DatasetError(
            "Unsupported evaluation dataset split."
        )

    dataset = load_dataset(
        DATASET_DIRECTORY / f"{split}.json"
    )

    if dataset.split != split:

        raise DatasetError(
            "Dataset split does not match requested split."
        )

    return dataset


def normalize_prompt(prompt: str) -> str:

    return " ".join(
        prompt.casefold().split()
    )


def validate_dataset_separation(
    development: EvaluationDataset,
    validation: EvaluationDataset,
) -> None:

    if development.split != "development":

        raise DatasetError(
            "Expected development dataset."
        )

    if validation.split != "validation":

        raise DatasetError(
            "Expected validation dataset."
        )

    development_ids = {
        case.id
        for case in development.cases
    }

    validation_ids = {
        case.id
        for case in validation.cases
    }

    if development_ids & validation_ids:

        raise DatasetError(
            "Evaluation datasets contain overlapping IDs."
        )

    development_prompts = {
        normalize_prompt(case.incident)
        for case in development.cases
    }

    validation_prompts = {
        normalize_prompt(case.incident)
        for case in validation.cases
    }

    if development_prompts & validation_prompts:

        raise DatasetError(
            "Evaluation datasets contain overlapping prompts."
        )


def get_case(
    dataset: EvaluationDataset,
    case_id: str,
) -> EvaluationCase:

    for case in dataset.cases:

        if case.id == case_id:

            return case

    raise DatasetError(
        "Evaluation case not found."
    )
