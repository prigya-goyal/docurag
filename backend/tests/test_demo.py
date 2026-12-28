import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import app
from app.services import demo
from app.services.processing import pipeline


@pytest.fixture
def client(tmp_path, monkeypatch):
    class FakeEmbedder:
        def embed_documents(self, texts):
            return [[1.0, 0.0]] * len(texts)

    class FakeStore:
        def upsert(self, **_):
            pass

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(get_settings(), "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(pipeline, "SessionLocal", sessions)
    monkeypatch.setattr(pipeline, "get_embedding_provider", FakeEmbedder)
    monkeypatch.setattr(pipeline, "get_vector_store", FakeStore)

    def session():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = session
    yield TestClient(app)
    app.dependency_overrides.clear()


def start(client):
    login = client.post("/api/auth/demo").json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    return headers, client.get("/api/knowledge-bases", headers=headers).json()[0]["id"]


def test_demo_comes_with_documents_ready_to_ask(client):
    headers, kb_id = start(client)
    documents = client.get(f"/api/knowledge-bases/{kb_id}/documents", headers=headers).json()
    assert {(d["filename"], d["status"]) for d in documents} == {
        ("silver-health-plan.md", "COMPLETED"), ("gold-health-plan.md", "COMPLETED"),
    }


def test_visitors_cannot_see_each_other(client):
    first, first_kb = start(client)
    second, second_kb = start(client)
    assert first_kb != second_kb
    assert client.get(f"/api/knowledge-bases/{first_kb}", headers=second).status_code in (403, 404)


def test_deleting_a_demo_document_keeps_the_sample(client, monkeypatch):
    monkeypatch.setattr("app.api.documents.delete_document_from_indexes", lambda _id: None)
    headers, kb_id = start(client)
    for d in client.get(f"/api/knowledge-bases/{kb_id}/documents", headers=headers).json():
        assert client.delete(f"/api/knowledge-bases/{kb_id}/documents/{d['id']}", headers=headers).status_code == 200
    assert len(list(demo.SAMPLE_DIR.glob("*.md"))) == 2


def test_comparison_sees_everything_in_short_documents(client, monkeypatch):
    prompts = []

    class FakeLLM:
        def generate(self, system, user, max_tokens):
            prompts.append(user)
            return "### CHANGED\n* Room rent [1]"

    monkeypatch.setattr("app.api.compare.get_llm_provider", FakeLLM)
    headers, kb_id = start(client)
    documents = {d["filename"]: d["id"] for d in client.get(f"/api/knowledge-bases/{kb_id}/documents", headers=headers).json()}
    order = ["silver-health-plan.md", "gold-health-plan.md"]
    result = client.post(f"/api/knowledge-bases/{kb_id}/compare", headers=headers,
                         json={"document_ids": [documents[name] for name in order]}).json()
    assert result["documents_compared"] == order
    assert "up to Rs 5,000 per day" in prompts[0] and "no limit on room rent" in prompts[0]


def test_dashboard_shows_readable_status(client):
    headers, _ = start(client)
    assert client.get("/api/dashboard", headers=headers).json()["processing_status"] == {"COMPLETED": 2}
