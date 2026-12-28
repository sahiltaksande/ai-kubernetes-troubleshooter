import argparse
import asyncio
import json

from pathlib import Path
from datetime import datetime, timezone

from agents.evaluation.dataset import (
    load_builtin_dataset,
    get_case,
)

from agents.evaluation.settings import (
    judge_settings,
)

from agents.evaluation.semantic_judge import (
    SemanticJudge,
)

from agents.evaluation.judge_calibration import (
    build_calibration_cases,
    assess_calibration,
)

from agents.evaluation.judge_input import (
    sanitize_value,
    prepare_judge_input,
)


DEFAULT_SOURCE = Path(
    ".local/agent-evaluation/mcp-oom-incident.json"
)

OUTPUT_DIRECTORY = Path(
    ".local/agent-evaluation/calibration"
)

CALIBRATION_IDS = (
    "CAL001",
    "CAL002",
    "CAL003",
    "CAL004",
)


async def run_calibration(
    calibration_id: str,
    source: Path,
    *,
    execute: bool = False,
) -> int:

    original_bytes = source.read_bytes()

    original = json.loads(original_bytes)

    dataset = load_builtin_dataset(
        "development"
    )

    case = get_case(dataset, "AE002")

    calibration_cases = {
        item.id: item
        for item in build_calibration_cases(
            original
        )
    }

    calibration = calibration_cases[
        calibration_id
    ]

    prepared = prepare_judge_input(
        case,
        calibration.result,
        settings=judge_settings,
    )

    print("=" * 65)
    print("SEMANTIC JUDGE CALIBRATION")
    print("=" * 65)

    print("Case:", calibration.id)

    print(
        "Description:",
        calibration.description,
    )

    print("Model:", judge_settings.model)

    print(
        "Estimated input tokens:",
        prepared.estimated_input_tokens,
    )

    print(
        "Maximum output tokens:",
        judge_settings.max_output_tokens,
    )

    print(
        "Maximum total tokens:",
        judge_settings.max_total_tokens,
    )

    print(
        "Execution enabled:",
        execute,
    )

    if not execute:

        print("\nDry run completed.")
        print("New API requests: 0")

        return 0

    if not judge_settings.enabled:

        raise RuntimeError(
            "Semantic judge is disabled. "
            "Set EVALUATION_JUDGE_ENABLED=true."
        )

    judge = SemanticJudge(
        settings=judge_settings
    )

    evaluation = await judge.evaluate(
        case,
        calibration.result,
    )

    assessment = assess_calibration(
        calibration,
        evaluation,
    )

    serialized = evaluation.model_dump(
        mode="json"
    )

    if serialized["response"] is not None:

        serialized["response"] = sanitize_value(
            serialized["response"]
        )

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    directory = OUTPUT_DIRECTORY / run_id

    directory.mkdir(
        parents=True,
        exist_ok=False,
    )

    original_unchanged = (
        source.read_bytes() == original_bytes
    )

    artifact = {
        "run_id": run_id,
        "calibration_id": calibration.id,
        "description": calibration.description,
        "source_case": case.id,
        "dataset_version": dataset.dataset_version,
        "label_status": case.label_status,
        "judge_result": serialized,
        "calibration_assessment": assessment,
        "original_unchanged": original_unchanged,
    }

    output = directory / (
        calibration.id.lower() + ".json"
    )

    output.write_text(
        json.dumps(
            artifact,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        ),
        encoding="utf-8",
    )

    print("\nCALIBRATION RESULT")

    print(
        json.dumps(
            artifact,
            indent=2,
            ensure_ascii=False,
        )
    )

    print("\nSaved:", output)

    print("New investigation requests: 0")
    print("New MCP calls: 0")

    if not original_unchanged:

        raise RuntimeError(
            "Original investigation changed."
        )

    if assessment["status"] == "passed":

        return 0

    if assessment["status"] == "failed":

        return 1

    return 2


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Execute one semantic judge "
            "calibration case."
        )
    )

    parser.add_argument(
        "--case",
        required=True,
        choices=CALIBRATION_IDS,
    )

    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
    )

    parser.add_argument(
        "--execute",
        action="store_true",
        help=(
            "Explicitly authorize one "
            "live judge request."
        ),
    )

    args = parser.parse_args()

    return asyncio.run(
        run_calibration(
            args.case,
            args.source,
            execute=args.execute,
        )
    )


if __name__ == "__main__":

    raise SystemExit(main())
