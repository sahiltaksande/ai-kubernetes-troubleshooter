import json

from copy import deepcopy
from datetime import datetime, timezone


class EvidenceLimitExceeded(RuntimeError):
    pass


class EvidenceRegistry:

    def __init__(self, max_total_bytes: int = 131072):

        if max_total_bytes <= 0:
            raise ValueError("Evidence limit must be positive.")

        self.max_total_bytes = max_total_bytes
        self.total_bytes = 0
        self._records = []

    def add(
        self,
        tool: str,
        arguments: dict,
        result: dict
    ) -> str:

        if result.get("success") is not True:
            raise ValueError(
                "Failed tool calls cannot be registered as evidence."
            )

        if result.get("data") is None:
            raise ValueError("Evidence data is missing.")

        evidence_id = f"E{len(self._records) + 1}"

        record = {
            "id": evidence_id,
            "tool": tool,
            "arguments": deepcopy(arguments),
            "data": deepcopy(result["data"]),
            "collected_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "latency_ms": result.get("latency_ms")
        }

        size_bytes = len(
            json.dumps(
                record,
                ensure_ascii=False
            ).encode("utf-8")
        )

        if self.total_bytes + size_bytes > self.max_total_bytes:
            raise EvidenceLimitExceeded(
                "Investigation evidence storage limit exceeded."
            )

        self._records.append(record)
        self.total_bytes += size_bytes

        return evidence_id

    def get(self, evidence_id: str) -> dict:

        for record in self._records:
            if record["id"] == evidence_id:
                return deepcopy(record)

        raise KeyError("Evidence ID not found.")

    def records(self) -> list[dict]:

        return deepcopy(self._records)

    def summary(self) -> dict:

        return {
            "evidence_count": len(self._records),
            "total_bytes": self.total_bytes,
            "max_total_bytes": self.max_total_bytes,
            "remaining_bytes": (
                self.max_total_bytes - self.total_bytes
            )
        }
