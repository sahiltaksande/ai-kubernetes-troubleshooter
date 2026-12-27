from rag.ingestion.chunk_schema import RunbookChunk


PAYLOAD_SCHEMA_VERSION = 1

EMBEDDING_PROFILE = "raw-context-v1"

INDEX_OWNER = "sre-runbook-indexer"


def build_payload(
    chunk: RunbookChunk,
    *,
    embedding_model: str,
    dimensions: int,
) -> dict:

    metadata = chunk.metadata

    return {
        "index_owner": INDEX_OWNER,
        "payload_schema_version": PAYLOAD_SCHEMA_VERSION,
        "embedding_profile": EMBEDDING_PROFILE,

        "chunk_id": str(chunk.chunk_id),

        "runbook_id": metadata.id,
        "title": metadata.title,
        "version": metadata.version,

        "category": metadata.category,
        "incident_type": metadata.incident_type,
        "severity": metadata.severity,

        "tags": list(metadata.tags),

        "related_alerts": list(
            metadata.related_alerts
        ),

        "diagnostic_tools": list(
            metadata.diagnostic_tools
        ),

        "approval_required": (
            metadata.approval_required
        ),

        "source": chunk.source,
        "section": chunk.section,
        "chunk_index": chunk.chunk_index,

        "content": chunk.content,

        "document_hash": chunk.document_hash,
        "content_hash": chunk.content_hash,

        "embedding_provider": "gemini",
        "embedding_model": embedding_model,
        "embedding_dimensions": dimensions,
    }
