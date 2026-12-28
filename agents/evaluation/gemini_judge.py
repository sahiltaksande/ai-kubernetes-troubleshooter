import os

from google import genai
from google.genai import types

from agents.provider_errors import (
    classify_provider_error,
)

from agents.evaluation.judge_provider import (
    JudgeProviderResponse,
    JudgeProviderError,
)

from agents.evaluation.judge_input import (
    PreparedJudgeInput,
)

from agents.evaluation.judge_prompt import (
    JUDGE_SYSTEM_PROMPT,
)

from agents.evaluation.judge_schemas import (
    SemanticJudgeResponse,
)

from agents.evaluation.settings import (
    JudgeSettings,
)


def build_judge_schema() -> dict:

    schema = SemanticJudgeResponse.model_json_schema()

    def normalize(value):

        if isinstance(value, dict):

            return {
                key: normalize(item)
                for key, item in value.items()
                if key not in {
                    "additionalProperties",
                    "default",
                    "title",
                    "pattern",
                    "minLength",
                    "maxLength",
                    "minItems",
                    "maxItems",
                    "minimum",
                    "maximum",
                    "exclusiveMinimum",
                    "exclusiveMaximum",
                    "multipleOf",
                    "format",
                    "uniqueItems",
                }
            }

        if isinstance(value, list):

            return [
                normalize(item)
                for item in value
            ]

        return value

    schema = normalize(schema)

    dimension_schema = schema["$defs"][
        "DimensionAssessment"
    ]

    required = dimension_schema.setdefault(
        "required",
        [],
    )

    if "score" not in required:

        required.append("score")

    return schema


class GeminiJudgeProvider:

    @staticmethod
    def build_config(
        settings: JudgeSettings,
    ):

        return types.GenerateContentConfig(

            system_instruction=JUDGE_SYSTEM_PROMPT,

            temperature=settings.temperature,

            max_output_tokens=(
                settings.max_output_tokens
            ),

            response_mime_type="application/json",

            response_json_schema=build_judge_schema(),

            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True,
                )
            ),

            candidate_count=1,

            thinking_config=types.ThinkingConfig(
                include_thoughts=False,
            ),

        )

    async def generate(
        self,
        prepared: PreparedJudgeInput,
        settings: JudgeSettings,
    ) -> JudgeProviderResponse:

        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:

            raise JudgeProviderError(
                "JUDGE_API_KEY_MISSING"
            )

        try:

            client = genai.Client(

                api_key=api_key,

                http_options=types.HttpOptions(

                    timeout=(
                        settings.timeout_seconds
                        * 1000
                    ),

                    retry_options=types.HttpRetryOptions(
                        attempts=1,
                    ),

                ),

            )

            async with client.aio as async_client:

                response = await (
                    async_client.models.generate_content(

                        model=settings.model,

                        contents=prepared.prompt,

                        config=self.build_config(
                            settings
                        ),

                    )
                )

                usage = response.usage_metadata

                finish_reason = None

                if response.candidates:

                    reason = (
                        response.candidates[0]
                        .finish_reason
                    )

                    if reason is not None:

                        finish_reason = getattr(
                            reason,
                            "value",
                            str(reason),
                        )

                text = ""

                if finish_reason == "STOP":

                    text = response.text or ""

                return JudgeProviderResponse(

                    text=text,

                    finish_reason=finish_reason,

                    input_tokens=getattr(
                        usage,
                        "prompt_token_count",
                        None,
                    ),

                    output_tokens=getattr(
                        usage,
                        "candidates_token_count",
                        None,
                    ),

                    thinking_tokens=getattr(
                        usage,
                        "thoughts_token_count",
                        None,
                    ),

                    total_tokens=getattr(
                        usage,
                        "total_token_count",
                        None,
                    ),

                )

        except TimeoutError:

            raise

        except Exception as error:

            classified = classify_provider_error(
                error
            )

            if classified is not None:

                raise JudgeProviderError(
                    classified[0].upper()
                ) from None

            raise JudgeProviderError(
                "JUDGE_PROVIDER_FAILED"
            ) from None
