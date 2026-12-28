from agents.observability.instrumentation import (
    safe_span,
    set_attributes,
    mark_success,
)


class TracedEmbeddingProvider:

    def __init__(self, provider):

        self._provider = provider

    def __getattr__(self, name):

        return getattr(self._provider, name)

    def embed(self, text):

        with safe_span("rag.embedding") as span:

            result = self._provider.embed(text)

            if span is not None:

                try:

                    set_attributes(span, {
                        "gen_ai.provider.name": "google",
                        "gen_ai.operation.name": "embeddings",
                        "gen_ai.request.model": result.model,
                        "gen_ai.usage.input_tokens":
                            result.input_tokens,
                        "sre.embedding.dimensions":
                            result.dimensions,
                        "sre.embedding.input_characters":
                            result.input_characters,
                        "sre.embedding.api_attempts":
                            result.attempts,
                        "sre.embedding.latency_ms":
                            result.latency_ms,
                    })

                except Exception:

                    pass

                mark_success(span)

            return result


class TracedVectorClient:

    def __init__(self, client):

        self._client = client

    def __getattr__(self, name):

        return getattr(self._client, name)

    def query_points(self, *args, **kwargs):

        with safe_span("rag.vector_search") as span:

            set_attributes(span, {
                "db.system.name": "qdrant",
                "db.operation.name": "query_points",
                "sre.rag.requested_top_k":
                    kwargs.get("limit"),
                "sre.rag.score_threshold":
                    kwargs.get("score_threshold"),
            })

            result = self._client.query_points(
                *args,
                **kwargs
            )

            if span is not None:

                try:

                    set_attributes(span, {
                        "sre.rag.returned_points":
                            len(result.points),
                    })

                except Exception:

                    pass

                mark_success(span)

            return result


class TracedVectorStore:

    def __init__(self, store):

        self._store = store

        self.client = TracedVectorClient(
            store.client
        )

    def __getattr__(self, name):

        return getattr(self._store, name)

    def ensure_collection(self):

        with safe_span("rag.collection_check") as span:

            result = self._store.ensure_collection()

            if span is not None:

                try:

                    set_attributes(span, {
                        "db.system.name": "qdrant",
                        "sre.rag.collection_dimensions":
                            result.get("dimensions"),
                        "sre.rag.collection_points":
                            result.get("points_count"),
                    })

                except Exception:

                    pass

                mark_success(span)

            return result
