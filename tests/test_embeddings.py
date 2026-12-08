import pytest
#import ImportError
from app import embeddings


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


def fake_ollama(calls, dim=768):
    """Records each request and returns one vector per input.

    The first number in each vector is the length of its text, so tests
    can check the results came back in the right order.
    """
    def post(url, json=None, timeout=None):
        calls.append(json)
        vectors = [[float(len(t))] + [0.0] * (dim - 1) for t in json["input"]]
        return FakeResponse({"embeddings": vectors})
    return post


def test_documents_get_the_document_prefix(monkeypatch):
    calls = []
    monkeypatch.setattr(embeddings.httpx, "post", fake_ollama(calls))
    embeddings.embed(["hello"])
    assert calls[0]["input"] == ["search_document: hello"]


def test_queries_get_the_query_prefix(monkeypatch):
    calls = []
    monkeypatch.setattr(embeddings.httpx, "post", fake_ollama(calls))
    embeddings.embed(["hello"], kind="query")
    assert calls[0]["input"] == ["search_query: hello"]


def test_unknown_kind_rejected():
    with pytest.raises(ValueError):
        embeddings.embed(["hello"], kind="nonsense")


def test_empty_list_makes_no_request(monkeypatch):
    calls = []
    monkeypatch.setattr(embeddings.httpx, "post", fake_ollama(calls))
    assert embeddings.embed([]) == []
    assert calls == []


def test_large_lists_are_batched_and_keep_their_order(monkeypatch):
    calls = []
    monkeypatch.setattr(embeddings.httpx, "post", fake_ollama(calls))
    texts = ["a" * n for n in range(1, 71)]
    vectors = embeddings.embed(texts)
    assert len(calls) == 3                      # 32 + 32 + 6
    assert len(vectors) == 70
    prefix = len("search_document: ")
    assert [v[0] for v in vectors] == [float(prefix + len(t)) for t in texts]


def test_wrong_vector_size_raises(monkeypatch):
    monkeypatch.setattr(embeddings.httpx, "post", fake_ollama([], dim=3))
    with pytest.raises(embeddings.EmbeddingError):
        embeddings.embed(["hello"])


def test_wrong_vector_count_raises(monkeypatch):
    def post(url, json=None, timeout=None):
        return FakeResponse({"embeddings": []})
    monkeypatch.setattr(embeddings.httpx, "post", post)
    with pytest.raises(embeddings.EmbeddingError):
        embeddings.embed(["hello"])