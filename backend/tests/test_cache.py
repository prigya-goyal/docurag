import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.cache import faq_cache, retrieval_cache
from app.core.config import get_settings
from app.core.database import Base
from app.models.models import Document, KnowledgeBase, ProcessingStatus, User
from app.services.rag import pipeline
from app.services.retrieval.hybrid import cache_fingerprint


@pytest.fixture
def db():
    faq_cache.clear()
    retrieval_cache.clear()
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id="u", email="u@example.com", hashed_password="x", full_name="U"))
        session.add(KnowledgeBase(id="kb", owner_id="u", name="KB"))
        session.commit()
        yield session


def add_document(db, doc_id):
    db.add(
        Document(
            id=doc_id,
            knowledge_base_id="kb",
            owner_id="u",
            filename=f"{doc_id}.txt",
            file_type="txt",
            file_size_bytes=1,
            storage_path=doc_id,
            status=ProcessingStatus.COMPLETED,
        )
    )
    db.commit()


@pytest.fixture
def answers(monkeypatch):
    """Replaces search and the LLM; the 'document' text can be changed mid-test."""
    state = {"text": "Fee is 5000", "llm_calls": 0}

    class FakeLLM:
        last_input_tokens = last_output_tokens = 0

        def generate(self, **_):
            state["llm_calls"] += 1
            return f"{state['text']} [1]"

    def fake_search(*_args, **_kwargs):
        meta = {"document_id": "d", "filename": "f", "page_number": 1}
        return [{"chunk_id": "c", "text": state["text"], "metadata": meta, "hybrid_score": 0.9}]

    monkeypatch.setattr(pipeline, "get_llm_provider", FakeLLM)
    monkeypatch.setattr(pipeline, "hybrid_retrieve", fake_search)
    monkeypatch.setattr(pipeline, "rerank", lambda _q, chunks: chunks)
    return state


def test_same_question_uses_cache(db, answers):
    add_document(db, "old")
    pipeline.answer_question(db, "Fee?", "kb", [])
    pipeline.answer_question(db, "Fee?", "kb", [])
    assert answers["llm_calls"] == 1


def test_replacing_a_document_gives_a_fresh_answer(db, answers):
    add_document(db, "old")
    assert "5000" in pipeline.answer_question(db, "Fee?", "kb", [])["answer"]

    db.query(Document).delete()
    add_document(db, "new")
    answers["text"] = "Fee is 9000"

    assert "9000" in pipeline.answer_question(db, "Fee?", "kb", [])["answer"]


def test_evaluation_can_skip_the_cache(db, answers):
    add_document(db, "old")
    pipeline.answer_question(db, "Fee?", "kb", [], use_cache=False)
    pipeline.answer_question(db, "Fee?", "kb", [], use_cache=False)
    assert answers["llm_calls"] == 2


def test_changing_a_search_setting_changes_the_fingerprint(db, monkeypatch):
    before = cache_fingerprint(db, "kb")
    settings = get_settings()
    monkeypatch.setattr(settings, "RERANKER_ENABLED", not settings.RERANKER_ENABLED)
    assert cache_fingerprint(db, "kb") != before
