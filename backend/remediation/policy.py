from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ALLOWED_NAMESPACE = "devsecops"

ALLOWED_DEPLOYMENTS = {
    "sre-test-imagepull",
}

ALLOWED_IMAGES = {
    "nginx:alpine",
}

ALLOWED_CONTAINERS = {
    "nginx",
}


class RemediationRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "restart_deployment",
        "update_image",
    ]

    namespace: str
    deployment: str

    container: str | None = None
    image: str | None = None

    rationale: str = Field(
        min_length=1,
        max_length=2000,
    )

    @model_validator(mode="after")
    def validate_policy(self):

        if self.namespace != ALLOWED_NAMESPACE:
            raise ValueError("Namespace is not authorized")

        if self.deployment not in ALLOWED_DEPLOYMENTS:
            raise ValueError("Deployment is not authorized")

        if self.action == "update_image":

            if self.container not in ALLOWED_CONTAINERS:
                raise ValueError("Container is not authorized")

            if self.image not in ALLOWED_IMAGES:
                raise ValueError("Image is not authorized")

        elif self.container is not None or self.image is not None:

            raise ValueError(
                "Restart does not accept image parameters"
            )

        return self
