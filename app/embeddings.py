import httpx

from app.config import settings

BATCH_SIZE = 32
PREFIXES = {"document": "search_document: ", "query": "search_query: "}


class EmbeddingError(Exception):
    pass


def embed(texts: list[str], kind: str = "document") -> list[list[float]]:
    """Turn texts into vectors. Use kind="query" for questions, "document" for stored text."""
    if kind not in PREFIXES:
        raise ValueError("kind must be 'document' or 'query'")

    prefixed = [PREFIXES[kind] + text for text in texts]
    vectors: list[list[float]] = []

    for start in range(0, len(prefixed), BATCH_SIZE):
        batch = prefixed[start:start + BATCH_SIZE]
        response = httpx.post(
            f"{settings.ollama_url}/api/embed",
            json={"model": settings.embedding_model, "input": batch},
            timeout=120,
        )
        response.raise_for_status()
        batch_vectors = response.json()["embeddings"]

        if len(batch_vectors) != len(batch):
            raise EmbeddingError("The embedding server returned the wrong number of vectors")
        for vector in batch_vectors:
            if len(vector) != settings.embedding_dim:
                raise EmbeddingError(
                    f"Expected {settings.embedding_dim} numbers per vector, got {len(vector)}"
                )
        vectors.extend(batch_vectors)

    return vectors