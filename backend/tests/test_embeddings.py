from app.services.embeddings import gemini_provider


def test_batches_are_paced(monkeypatch):
    sleeps, sizes = [], []
    monkeypatch.setattr(gemini_provider.time, "sleep", sleeps.append)
    provider = gemini_provider.GeminiEmbeddingProvider(api_key="test")

    def fake_batch(texts, _task):
        sizes.append(len(texts))
        return [[0.0]] * len(texts)

    monkeypatch.setattr(provider, "_embed_batch", fake_batch)

    assert len(provider.embed_documents(["text"] * 113)) == 113
    assert sizes == [20, 20, 20, 20, 20, 13]
    assert len(sleeps) == 5  # between batches only

    texts_per_minute = gemini_provider.BATCH_SIZE * 60 / gemini_provider.SECONDS_BETWEEN_BATCHES
    assert texts_per_minute < 100
