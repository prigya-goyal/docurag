"""
The tools the agent can use. All of them only read, and only the documents of
the current knowledge base, so a bad decision by the LLM can never change data
or reach another user's files.
"""
from __future__ import annotations

import ast
import operator
import re

from sqlalchemy.orm import Session

from app.models.models import Chunk, Document, ProcessingStatus
from app.services.rag.grounding import find_numbers
from app.services.retrieval.hybrid import hybrid_retrieve
from app.services.retrieval.rerank import rerank

MAX_DOCUMENT_CHUNKS = 40
MAX_EXPRESSION_LENGTH = 200
# Numbers a calculation may use without a source: percent, months in a year, and "1 +".
FREE_NUMBERS = {"1", "12", "100"}

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


class ToolError(Exception):
    """The message is shown to the LLM, so it can correct itself in the next step."""


def _format(value: float) -> str:
    value = round(value, 2) if abs(value) >= 1 else round(value, 4)
    return str(int(value)) if value == int(value) else str(value)


def _calculate(node: ast.AST, parts: list[str]) -> float:
    """Returns the value and adds every smaller calculation inside it to parts."""
    if isinstance(node, ast.Expression):
        return _calculate(node.body, parts)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        value = OPERATORS[type(node.op)](_calculate(node.left, parts), _calculate(node.right, parts))
        parts.append(f"{ast.unparse(node)} = {_format(value)}")
        return value
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_calculate(node.operand, parts))
    raise ToolError("Only numbers, + - * / and brackets are allowed.")


def _is_known(number: str, known: set[str]) -> bool:
    if number in known | FREE_NUMBERS:
        return True
    # A known percentage in its other forms: 18% as 0.18, 1.18 or 0.82
    value = float(number)
    return any(f"{percent * 100:.6g}" in known for percent in (value, value - 1, 1 - value) if 0 < percent < 1)


def calculate(expression: str, known_text: str) -> tuple[str, list[str]]:
    """Works out plain arithmetic, without eval().

    Returns the result and the smaller calculations inside the expression. For
    (21500 * 1.18) - 100 that is "25270" and ["21500 * 1.18 = 25370"], so the answer
    can state the 25370 too without the LLM working it out in its head.

    Every number must appear in known_text (excerpts, question, earlier results),
    so the LLM cannot calculate with a number it made up.
    """
    if not expression or len(expression) > MAX_EXPRESSION_LENGTH:
        raise ToolError("Give one short expression, for example 21500 * 18 / 100.")

    known = find_numbers(known_text)
    unknown = sorted(n for n in find_numbers(expression) if not _is_known(n, known))
    if unknown:
        raise ToolError(
            f"{', '.join(unknown)} not found in the excerpts or the question. "
            "Search for the number first."
        )

    cleaned = re.sub(r"(?<=\d),(?=\d)", "", expression)
    cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", cleaned)
    parts: list[str] = []
    try:
        result = _format(_calculate(ast.parse(cleaned.strip(), mode="eval"), parts))
    except ZeroDivisionError:
        raise ToolError("Division by zero.") from None
    except (SyntaxError, ValueError, OverflowError, RecursionError):
        raise ToolError("Not a valid calculation. Use only numbers, + - * / and brackets.") from None

    return result, parts[:-1]  # the last part is the whole expression


def document_excerpts(db: Session, doc: Document, limit: int) -> tuple[list[dict], int]:
    """Returns excerpts from a whole document in reading order, and its total number of excerpts."""
    chunks = db.query(Chunk).filter(Chunk.document_id == doc.id).order_by(Chunk.chunk_index).all()
    total = len(chunks)
    if total > limit:  # too long: take excerpts spread evenly from start to end
        step = (total - 1) / (limit - 1)
        chunks = [chunks[round(i * step)] for i in range(limit)]
    return [
        {
            "chunk_id": c.id,
            "text": c.text,
            "metadata": {
                "document_id": doc.id,
                "filename": doc.filename,
                "page_number": c.page_number,
                "section": c.section,
            },
            # Chosen by document, not by similarity, so there is no search score to report.
            "hybrid_score": 1.0,
        }
        for c in chunks
    ], total


class DocumentTools:
    def __init__(self, db: Session, knowledge_base_id: str, document_ids: list[str] | None):
        self.db = db
        self.knowledge_base_id = knowledge_base_id
        self.document_ids = document_ids
        query = db.query(Document).filter(
            Document.knowledge_base_id == knowledge_base_id, Document.status == ProcessingStatus.COMPLETED
        )
        if document_ids:
            query = query.filter(Document.id.in_(document_ids))
        self.documents = query.order_by(Document.created_at).all()

    def _find_document(self, name: str) -> Document:
        wanted = name.strip().lower()
        matches = [d for d in self.documents if d.filename.lower() == wanted]
        if not matches and wanted:
            matches = [d for d in self.documents if wanted in d.filename.lower()]
        if len(matches) != 1:
            raise ToolError(f"No single document named {name!r}. Use an exact name from the list of documents.")
        return matches[0]

    def search(self, query: str, document: str = "") -> list[dict]:
        if not query.strip():
            raise ToolError("The search needs a query.")
        ids = [self._find_document(document).id] if document else self.document_ids
        return rerank(query, hybrid_retrieve(self.db, query, self.knowledge_base_id, ids))

    def read_document(self, document: str) -> tuple[list[dict], int]:
        return document_excerpts(self.db, self._find_document(document), MAX_DOCUMENT_CHUNKS)
