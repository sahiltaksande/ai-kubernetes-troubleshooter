import asyncio

from dataclasses import dataclass

import httpx

from agents.evaluation.runner import EvaluationRun

from agents.evaluation.publisher_settings import (
    PublisherSettings,
)

from agents.evaluation.score_payload import (
    build_score_payload,
)


@dataclass(frozen=True)
class PublishResult:

    status: str

    score_count: int = 0

    requests: int = 0

    http_status: int | None = None

    error_code: str | None = None


def classify_http_status(status_code):

    if status_code in (401, 403):

        return "PUBLISH_ACCESS_DENIED"

    if status_code == 429:

        return "PUBLISH_RATE_LIMITED"

    if 500 <= status_code <= 599:

        return "PUBLISH_PROVIDER_UNAVAILABLE"

    if 400 <= status_code <= 499:

        return "PUBLISH_REQUEST_REJECTED"

    if 300 <= status_code <= 399:

        return "PUBLISH_REDIRECT_REJECTED"

    return "PUBLISH_UNEXPECTED_STATUS"


class ScorePublisher:

    def __init__(
        self,
        settings: PublisherSettings | None = None,
        *,
        transport=None,
    ):

        self.settings = settings

        self.transport = transport

    async def publish(
        self,
        run: EvaluationRun,
    ) -> PublishResult:

        try:

            settings = (
                self.settings
                if self.settings is not None
                else PublisherSettings()
            )

        except Exception:

            return PublishResult(
                status="failed",
                error_code="PUBLISH_CONFIG_INVALID",
            )

        if not settings.enabled:

            return PublishResult(
                status="disabled",
            )

        try:

            payload = build_score_payload(run)

        except Exception:

            return PublishResult(
                status="failed",
                error_code="PUBLISH_PAYLOAD_INVALID",
            )

        if not payload:

            return PublishResult(
                status="skipped",
                error_code="PUBLISH_NO_VALID_SCORES",
            )

        if len(payload) > 32:

            return PublishResult(
                status="failed",
                error_code="PUBLISH_SCORE_LIMIT",
            )

        headers = {
            "Authorization": (
                f"Bearer {settings.secret_key}"
            ),
            "langfuse-project-id":
                settings.project_id,
            "Content-Type":
                "application/json",
        }

        requests = 0

        try:

            async with asyncio.timeout(
                settings.timeout_seconds
            ):

                async with httpx.AsyncClient(
                    timeout=settings.timeout_seconds,
                    follow_redirects=False,
                    trust_env=False,
                    transport=self.transport,
                ) as client:

                    requests += 1

                    async with client.stream(
                        "POST",
                        settings.endpoint,
                        headers=headers,
                        json=payload,
                    ) as response:

                        status_code = (
                            response.status_code
                        )

                        if status_code in (
                            200, 201, 202, 204
                        ):

                            return PublishResult(
                                status="accepted",
                                score_count=len(payload),
                                requests=requests,
                                http_status=status_code,
                            )

                        return PublishResult(
                            status="failed",
                            score_count=len(payload),
                            requests=requests,
                            http_status=status_code,
                            error_code=classify_http_status(
                                status_code
                            ),
                        )

        except (
            TimeoutError,
            httpx.TimeoutException,
        ):

            return PublishResult(
                status="timeout",
                score_count=len(payload),
                requests=requests,
                error_code="PUBLISH_TIMEOUT",
            )

        except httpx.RequestError:

            return PublishResult(
                status="failed",
                score_count=len(payload),
                requests=requests,
                error_code="PUBLISH_NETWORK_ERROR",
            )

        except Exception:

            return PublishResult(
                status="failed",
                score_count=len(payload),
                requests=requests,
                error_code="PUBLISH_EXECUTION_FAILED",
            )
