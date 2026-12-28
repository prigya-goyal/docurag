"""A ready-to-use account for visitors who only want a quick look."""
from __future__ import annotations

import secrets
import shutil
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.models import Document, KnowledgeBase, ProcessingStatus, User
from app.services.processing.pipeline import process_document

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "demo"
DESCRIPTION = (
    "Two made-up insurance policies. Turn on Agent and ask: "
    "What does the Silver plan cost a family per year with tax, and how much more is Gold?"
)


def create_demo_account(db: Session) -> User:
    """Every visitor gets a separate account, so nobody sees another visitor's chats or files."""
    user = User(
        email=f"demo-{secrets.token_hex(6)}@example.com",
        full_name="Demo user",
        hashed_password=hash_password(secrets.token_urlsafe(32)),  # nobody knows it, so nobody can log in with it
    )
    db.add(user)
    db.flush()
    kb = KnowledgeBase(owner_id=user.id, name="Health policies (sample)", description=DESCRIPTION)
    db.add(kb)
    db.flush()

    folder = Path(get_settings().UPLOAD_DIR) / kb.id
    folder.mkdir(parents=True, exist_ok=True)
    documents = []
    for sample in sorted(SAMPLE_DIR.glob("*.md")):
        # A copy, because deleting a document in the app also deletes its file.
        path = shutil.copy(sample, folder / sample.name)
        documents.append(
            Document(
                knowledge_base_id=kb.id,
                owner_id=user.id,
                filename=sample.name,
                file_type="md",
                file_size_bytes=sample.stat().st_size,
                storage_path=str(path),
                status=ProcessingStatus.UPLOADING,
            )
        )
    db.add_all(documents)
    db.commit()

    # Done before the visitor gets in, so the first question already works.
    for document in documents:
        process_document(document.id)
    db.refresh(user)
    return user
