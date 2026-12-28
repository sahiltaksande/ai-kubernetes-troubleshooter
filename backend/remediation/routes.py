import os
import secrets

from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select

from backend.database import SessionLocal
from backend.models import Incident, Remediation
from backend.remediation.policy import RemediationRequest
from backend.remediation.executor import execute_remediation


router = APIRouter(
    prefix="/remediations",
    tags=["Remediation"],
)


def now():
    return datetime.now(timezone.utc)


def authorize(authorization):

    expected = os.getenv("SRE_APPROVAL_TOKEN")

    if not expected:
        raise HTTPException(503, "Approval token not configured")

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Unauthorized")

    if not secrets.compare_digest(
        authorization.removeprefix("Bearer "),
        expected,
    ):
        raise HTTPException(401, "Unauthorized")


def serialize(row):

    return {
        column.name: (
            getattr(row, column.name).isoformat()
            if isinstance(
                getattr(row, column.name), datetime
            )
            else getattr(row, column.name)
        )
        for column in Remediation.__table__.columns
    }


class Proposal(RemediationRequest):

    incident_id: str = Field(min_length=36, max_length=36)


class Decision(BaseModel):

    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]

    approved_by: str = Field(
        min_length=1, max_length=255
    )

    reason: str = Field(
        min_length=1, max_length=2000
    )


@router.post("", status_code=201)
def create_proposal(
    payload: Proposal,
    authorization: str | None = Header(default=None),
):

    authorize(authorization)

    with SessionLocal.begin() as session:

        incident = session.get(
            Incident, payload.incident_id
        )

        if not incident:
            raise HTTPException(404, "Incident not found")

        if incident.alert_status != "firing":
            raise HTTPException(409, "Incident is not active")

        if incident.namespace != payload.namespace:
            raise HTTPException(400, "Namespace mismatch")

        if not incident.pod.startswith(
            payload.deployment + "-"
        ):
            raise HTTPException(400, "Incident target mismatch")

        row = Remediation(
            id=str(uuid4()),
            incident_id=payload.incident_id,
            action=payload.action,
            namespace=payload.namespace,
            deployment=payload.deployment,
            parameters={
                "container": payload.container,
                "image": payload.image,
            },
            rationale=payload.rationale,
            status="pending_approval",
            created_at=now(),
        )

        session.add(row)
        session.flush()

        return serialize(row)


@router.get("")
def list_remediations(
    authorization: str | None = Header(default=None),
):

    authorize(authorization)

    with SessionLocal() as session:

        rows = session.scalars(
            select(Remediation).order_by(
                Remediation.created_at.desc()
            )
        )

        return [serialize(row) for row in rows]


@router.post("/{remediation_id}/decision")
def decide(
    remediation_id: str,
    payload: Decision,
    authorization: str | None = Header(default=None),
):

    authorize(authorization)

    with SessionLocal.begin() as session:

        row = session.scalar(
            select(Remediation)
            .where(Remediation.id == remediation_id)
            .with_for_update()
        )

        if not row:
            raise HTTPException(404, "Remediation not found")

        if row.status != "pending_approval":
            raise HTTPException(409, "Already decided")

        row.status = (
            "approved"
            if payload.decision == "approve"
            else "rejected"
        )

        row.approved_by = payload.approved_by
        row.decision_reason = payload.reason
        row.decision_at = now()

        return serialize(row)


@router.post("/{remediation_id}/execute")
def execute(
    remediation_id: str,
    authorization: str | None = Header(default=None),
):

    authorize(authorization)

    if os.getenv("SRE_REMEDIATION_ENABLED") != "true":
        raise HTTPException(403, "Execution disabled")

    with SessionLocal.begin() as session:

        row = session.scalar(
            select(Remediation)
            .where(Remediation.id == remediation_id)
            .with_for_update()
        )

        if not row:
            raise HTTPException(404, "Remediation not found")

        if row.status != "approved":
            raise HTTPException(409, "Approval required")

        incident = session.get(
            Incident, row.incident_id
        )

        if not incident or incident.alert_status != "firing":
            raise HTTPException(409, "Incident is not active")

        request = RemediationRequest.model_validate({
            "action": row.action,
            "namespace": row.namespace,
            "deployment": row.deployment,
            "rationale": row.rationale,
            **row.parameters,
        })

        row.status = "executing"

    try:

        result = execute_remediation(request)

        status = "executed"
        recovery_status = "pending_verification"

    except Exception as error:

        result = {
            "error_type": type(error).__name__,
            "message": "Execution failed or outcome uncertain",
        }

        status = "failed"
        recovery_status = "unknown"

    with SessionLocal.begin() as session:

        row = session.get(Remediation, remediation_id)

        row.status = status
        row.executed_at = now()
        row.execution_result = result
        row.recovery_status = recovery_status

        return serialize(row)


from backend.remediation.recovery import verify_recovery


@router.post("/{remediation_id}/verify")
def verify(
    remediation_id: str,
    authorization: str | None = Header(default=None),
):

    authorize(authorization)

    with SessionLocal.begin() as session:

        row = session.scalar(
            select(Remediation)
            .where(Remediation.id == remediation_id)
            .with_for_update()
        )

        if not row:
            raise HTTPException(404, "Remediation not found")

        if row.status != "executed":
            raise HTTPException(
                409, "Remediation has not been executed"
            )

        incident = session.get(
            Incident, row.incident_id
        )

        if not incident:
            raise HTTPException(404, "Incident not found")

        try:

            result = verify_recovery(row, incident)

        except Exception as error:

            result = {
                "status": "unknown",
                "verified_at": now().isoformat(),
                "error_type": type(error).__name__,
                "verification_method": "deterministic",
                "llm_requests": 0,
            }

        row.recovery_status = result["status"]

        row.execution_result = {
            **(row.execution_result or {}),
            "recovery_verification": result,
        }

        return result
