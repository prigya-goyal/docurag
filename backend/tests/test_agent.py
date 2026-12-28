import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.cache import retrieval_cache
from app.core.config import get_settings
from app.core.database import Base
from app.models.models import Chunk, Document, KnowledgeBase, ProcessingStatus, User
from app.services.rag import agent_tools, agentic
from app.services.rag.agent_tools import ToolError, calculate
from app.services.rag.grounding import NOT_FOUND_PHRASE, find_numbers
from app.services.retrieval.bm25_search import bm25_search


@pytest.fixture
def db(monkeypatch):
    retrieval_cache.clear()
    monkeypatch.setattr(get_settings(), "RERANKER_ENABLED", False)

    # Keyword search only, so the tests need no embedding model.
    def keyword_search(db, query, kb_id, document_ids=None):
        hits = bm25_search(db, query, kb_id, 10, document_ids)
        return [{**h, "hybrid_score": h["bm25_score"]} for h in hits]

    monkeypatch.setattr(agent_tools, "hybrid_retrieve", keyword_search)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(User(id="u", email="u@example.com", hashed_password="x", full_name="U"))
        for kb, name, texts in (
            ("kb", "silver.md", ["Premium for a family is Rs 21,500 plus 18% tax.", "Cataract surgery is covered.", "Room rent has a limit."]),
            ("kb", "gold.md", ["Premium for a family is Rs 32,000.", "Maternity is covered.", "Room rent has no limit."]),
            ("other", "secret.md", ["The secret premium is Rs 99."]),
        ):
            session.merge(KnowledgeBase(id=kb, owner_id="u", name=kb))
            session.add(Document(id=name, knowledge_base_id=kb, owner_id="u", filename=name, file_type="md",
                                 storage_path=name, status=ProcessingStatus.COMPLETED))
            for i, text in enumerate(texts):
                session.add(Chunk(id=f"{name}-{i}", document_id=name, knowledge_base_id=kb, text=text, page_number=1, chunk_index=i))
        session.commit()
        yield session


@pytest.fixture
def ask(db, monkeypatch):
    """ask(question, action, action, ..., answer): the fake LLM says these things one after another."""
    prompts = []

    def run(question, *script, history=(), document_ids=None):
        replies = iter(script)

        class FakeLLM:
            last_input_tokens, last_output_tokens = 10, 1

            def generate(self, system, user, max_tokens):
                prompts.append(user)
                reply = next(replies)
                return json.dumps(reply) if isinstance(reply, dict) else reply

        monkeypatch.setattr(agentic, "get_llm_provider", FakeLLM)
        return agentic.agentic_answer(db, question, "kb", list(history), document_ids)

    run.prompts = prompts
    return run


SEARCH = {"tool": "search", "query": "family premium tax", "document": "silver.md"}
FINISH = {"tool": "finish"}


def test_searches_calculates_and_cites(ask):
    result = ask("Family premium for Silver with tax?", SEARCH, {"tool": "calculate", "expression": "21,500 * (1 + 18%)"}, FINISH,
                 "It is Rs 25,370.00 [1].")
    assert [(s["tool"], s["result"]) for s in result["agent_steps"]] == [("search", "Found excerpts [1]"), ("calculate", "25370")]
    assert result["citations"][0]["filename"] == "silver.md"
    assert result["grounding_label"] != "LOW"  # the calculated number is not reported as unsupported
    assert result["usage"]["input_tokens"] == 40  # all four LLM calls are counted


def test_numbers_inside_one_long_calculation_are_supported_too(ask):
    result = ask("Premiums with tax, and the difference?", {"tool": "search", "query": "family premium tax"},
                 {"tool": "calculate", "expression": "(21500 * 1.18) - (32000 * 1.18)"}, FINISH,
                 "Silver is Rs 25,370 [1] and Gold is Rs 37,760 [2], so Gold is Rs 12,390 more.")
    assert result["agent_steps"][1]["result"] == "-12390"
    assert result["grounding_label"] != "LOW"


def test_made_up_number_is_rejected_and_the_agent_can_recover(ask):
    result = ask("Silver premium with tax?", {"tool": "calculate", "expression": "19999 * 1"}, SEARCH, FINISH, "Rs 21,500 [1]")
    assert result["agent_steps"][0]["result"].startswith("Error: 19999 not found")
    assert result["agent_steps"][1]["tool"] == "search"


def test_reads_a_whole_document_for_a_summary(ask):
    result = ask("Summarise Gold", {"tool": "read_document", "document": "gold"}, FINISH, "Covers maternity [2].")
    assert result["agent_steps"][0]["result"] == "Read 3 of 3 excerpts"
    assert result["citations"][0]["snippet"] == "Maternity is covered."


def test_same_excerpt_keeps_its_number_in_later_searches(ask):
    result = ask("Room rent?", {"tool": "search", "query": "room rent", "document": "gold.md"},
                 {"tool": "search", "query": "room rent"}, FINISH, "ok [1]")
    assert result["agent_steps"][0]["result"] == "Found excerpts [1]"
    assert "[1]" in result["agent_steps"][1]["result"] and "[2]" in result["agent_steps"][1]["result"]


def test_cannot_skip_the_documents(ask):
    result = ask("What is the capital of India?", FINISH, NOT_FOUND_PHRASE)
    assert [s["tool"] for s in result["agent_steps"]] == ["search"]
    assert result["citations"] == []


def test_refuses_without_an_llm_answer_when_nothing_is_found(ask):
    assert ask("zebra", FINISH)["answer"] == NOT_FOUND_PHRASE


@pytest.mark.parametrize("name", ["secret.md", "silver.md"])
def test_cannot_open_documents_outside_the_selection(ask, name):
    result = ask("premium", {"tool": "read_document", "document": name}, FINISH, "x", document_ids=["gold.md"])
    assert result["agent_steps"][0]["result"].startswith("Error: No single document")
    assert {c["filename"] for c in result["citations"]} <= {"gold.md"}


def test_stops_after_the_step_limit(ask):
    script = [{"tool": "search", "query": f"premium {n}"} for n in range(agentic.MAX_STEPS)]
    assert len(ask("premium?", *script, "Rs 21,500 [1]")["agent_steps"]) == agentic.MAX_STEPS


def test_stops_when_an_action_is_repeated(ask):
    assert len(ask("premium?", SEARCH, SEARCH, "Rs 21,500 [1]")["agent_steps"]) == 1


def test_recovers_from_a_reply_that_is_not_json(ask):
    result = ask("premium?", "I think I should search", SEARCH, FINISH, "Rs 21,500 [1]")
    assert result["agent_steps"][0]["result"].startswith("Error")
    assert "21,500" in result["answer"]


def test_remembers_the_conversation(ask):
    ask("And for Gold?", {"tool": "search", "query": "gold premium"}, FINISH, "Rs 32,000 [1]",
        history=[{"role": "user", "content": "What is the Silver family premium?"}])
    assert "What is the Silver family premium?" in ask.prompts[0]


@pytest.mark.parametrize("expression, expected", [
    ("(8000 - 8000 * 50 / 100) - 1000", "3000"), ("10,00,000 / 12", "83333.33"), ("-5 + 5.5", "0.5"), ("1 / 8", "0.125"),
])
def test_calculator(expression, expected):
    assert calculate(expression, expression)[0] == expected


@pytest.mark.parametrize("expression", ["21500 * 1.18", "21500 * 0.18", "21500 * 18%", "21500 * 0.82"])
def test_calculator_knows_the_other_forms_of_a_percentage(expression):
    calculate(expression, "Rs 21,500 plus 18% tax")
    with pytest.raises(ToolError):
        calculate(expression, "Rs 21,500 plus 5% tax")


@pytest.mark.parametrize("expression", ["", "2 ** 99", "__import__('os')", "abs(5)", "1 / 0", "1 +", "'a' * 5", "(" * 150 + "1" + ")" * 150, "1" * 201])
def test_calculator_rejects_everything_else(expression):
    with pytest.raises(ToolError):
        calculate(expression, expression)


def test_indian_and_western_number_formats_are_the_same_number():
    assert find_numbers("Rs 5,00,000.") == find_numbers("500,000") == find_numbers("500000") == {"500000"}
    assert find_numbers("pages 12,15") == {"12", "15"}


def test_every_llm_provider_can_be_created():
    from app.services.llm.anthropic_provider import AnthropicProvider
    from app.services.llm.gemini_provider import GeminiProvider
    from app.services.llm.openai_provider import OpenAILLMProvider

    for provider in (AnthropicProvider, GeminiProvider, OpenAILLMProvider):
        assert callable(provider(api_key="test", model="test").generate)
