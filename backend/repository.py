from datetime import datetime, timezone

from sqlalchemy import select

from backend.database import SessionLocal
from backend.models import Incident


TIMESTAMP_FIELDS = {
    "created_at",
    "started_at",
    "finished_at",
    "resolved_at",
}


def serialize(row):

    result = {}

    for column in Incident.__table__.columns:

        value = getattr(row, column.name)

        if isinstance(value, datetime):
            value = value.isoformat()

        result[column.name] = value

    return result


def save_incident(data):

    values = {}

    for column in Incident.__table__.columns:

        if column.name not in data:
            continue

        value = data[column.name]

        if column.name in TIMESTAMP_FIELDS and isinstance(value, str):
            value = datetime.fromisoformat(value)

        values[column.name] = value

    with SessionLocal.begin() as session:
        session.merge(Incident(**values))


def get_incident(incident_id):

    with SessionLocal() as session:

        row = session.get(Incident, incident_id)

        return serialize(row) if row else None


def list_incidents():

    with SessionLocal() as session:

        statement = select(Incident).order_by(
            Incident.created_at.desc()
        )

        return [
            serialize(row)
            for row in session.scalars(statement)
        ]


def restore_active_alerts():

    with SessionLocal() as session:

        statement = select(Incident).where(
            Incident.alert_status == "firing"
        ).order_by(Incident.created_at)

        return {
            row.fingerprint: row.id
            for row in session.scalars(statement)
        }


def recover_interrupted_incidents():

    with SessionLocal.begin() as session:

        statement = select(Incident).where(
            Incident.status.in_(["queued", "investigating"])
        )

        for row in session.scalars(statement):

            row.status = "interrupted"
            row.error = "Backend restarted during investigation"
            row.finished_at = datetime.now(timezone.utc)
