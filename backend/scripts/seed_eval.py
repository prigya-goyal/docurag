"""
Adds the 30-question evaluation set for "Sentiment Analysis Notes.pdf".

Run from the backend folder, with the exact knowledge base name:
    python -m scripts.seed_eval "college"

Safe to run twice: questions that already exist are skipped.
"""
import sys

from app.core.database import SessionLocal
from app.models.models import EvalQuestion, KnowledgeBase

DOCUMENT = "Sentiment Analysis Notes.pdf"

# (question, PDF page that holds the answer)
ANSWERABLE = [
    ("What does a probabilistic classifier tell us in addition to the predicted class?", 2),
    ("What is the difference between generative and discriminative classifiers?", 2),
    ("What is the bag of words representation?", 3),
    ("What are the two simplifying assumptions made by naive Bayes?", 4),
    ("Why can the denominator P(d) be dropped in naive Bayes?", 4),
    ("Why are naive Bayes calculations done in log space?", 5),
    ("What problem do zero probabilities cause in naive Bayes?", 5),
    ("How does naive Bayes handle unknown words?", 6),
    ("Does using a stop word list improve text classification?", 6),
    ("How does binary naive Bayes differ from standard naive Bayes?", 8),
    ("How is negation handled with the NOT_ prefix?", 8),
    ("How many words does the MPQA subjectivity lexicon have?", 9),
    ("Name four popular sentiment lexicons.", 9),
    ("How many final features does langid.py use?", 10),
    ("What are gold labels?", 11),
    ("What accuracy does the classifier that labels every tweet as not about pie get?", 12),
    ("What is the difference between microaveraging and macroaveraging?", 13),
    ("What is 10-fold cross-validation?", 14),
    ("What does the word bootstrapping refer to?", 16),
    ("What are representational harms?", 18),
    ("What information does a model card document?", 19),
    ("How many of the Federalist papers had disputed authorship?", 20),
]

# The document does not answer these, so the app should refuse.
UNANSWERABLE = [
    "What is the capital of India?",
    "How does BERT perform sentiment analysis?",
    "How many attention heads does the original Transformer have?",
    "How does an LSTM forget gate work?",
    "What learning rate was used to train GPT-3?",
    "Who won the 2011 Cricket World Cup?",
    "What is the kernel trick in support vector machines?",
    "What accuracy does a random forest get on the IMDB dataset?",
]


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit('Usage: python -m scripts.seed_eval "knowledge base name"')

    with SessionLocal() as db:
        matches = db.query(KnowledgeBase).filter(KnowledgeBase.name == sys.argv[1]).all()
        if len(matches) != 1:
            names = ", ".join(repr(kb.name) for kb in db.query(KnowledgeBase).all()) or "none"
            sys.exit(f"Found {len(matches)} knowledge bases named {sys.argv[1]!r}. Available: {names}")
        kb = matches[0]

        existing = {q.question for q in db.query(EvalQuestion).filter(EvalQuestion.knowledge_base_id == kb.id)}
        rows = [(q, DOCUMENT, page, True) for q, page in ANSWERABLE]
        rows += [(q, "", 0, False) for q in UNANSWERABLE]
        new = [row for row in rows if row[0] not in existing]
        for question, document, page, answerable in new:
            db.add(
                EvalQuestion(
                    knowledge_base_id=kb.id,
                    question=question,
                    expected_document=document,
                    expected_page=page,
                    is_answerable=answerable,
                )
            )
        db.commit()
        print(f"Added {len(new)} questions to {kb.name!r} ({len(rows) - len(new)} already there).")


if __name__ == "__main__":
    main()
