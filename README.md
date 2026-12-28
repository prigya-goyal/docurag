# DocuRAG – Universal Document Intelligence & RAG Platform

A production-style full-stack Retrieval-Augmented Generation platform.

---

## Upload • Ask • Cite • Evaluate

A full-stack RAG platform that lets users upload documents into knowledge bases, ask natural-language questions, and get grounded answers with exact page-level citations — backed by hybrid retrieval, optional cross-encoder reranking, a grounding confidence score, and an evaluation engine that measures quality from live pipeline runs.

Built with **React, TypeScript, FastAPI, Python, ChromaDB, SQLAlchemy, and the Gemini API**.

## Live Demo

**[Try DocuRAG](https://docurag-1.onrender.com)**

Press **Try the demo** on the login page: no sign-up, and two sample documents are ready. The first request can take about a minute because the free server sleeps when idle. Accounts are cleared when it restarts, so please don't upload anything private.

## 📸 Screenshots

**Agent mode: it searches both policies, calculates, then answers with sources**

![Agent mode](docs/agent.png)

**Answer with clickable citations**

![Answer with citations](docs/answer.png)

**Refuses when the answer is not in the document**

![Refusal](docs/refusal.png)

**Compare two documents point by point**

![Comparison](docs/compare.png)

**Retrieval debugger: the scores behind an answer to "How long is the waiting period for knee surgery?"**

![Retrieval debugger](docs/debugger.png)

**Upload documents and follow their status**

![Documents](docs/documents.png)

**Summarize a document**

![Summary](docs/summary.png)

**Login with a one-click demo**

![Login](docs/login.png)

## 📖 Overview

DocuRAG demonstrates a complete modern RAG pipeline rather than a basic "chat with PDF" demo: document ingestion with OCR fallback, structure-aware chunking, hybrid vector + BM25 retrieval, reranking, conversational query rewriting, grounded generation with citation traceability, and a developer-facing retrieval debugger and evaluation dashboard.

The project follows a modular, provider-agnostic architecture — every AI component (LLM, embeddings, reranker) is swappable via environment variables with zero hard-coded API keys — and can be run with Docker.

## ✨ Highlights

- 📄 Multi-format document ingestion (PDF, DOCX, PPTX, TXT, Markdown, CSV) with OCR fallback for scanned pages
- 🔍 Hybrid retrieval — semantic vector search + BM25 keyword search, fused with configurable weights
- 🎯 Optional cross-encoder reranking on top of hybrid candidates
- 🤖 Agent that chooses its own tools: search, read a whole document, or calculate
- 💬 Conversational RAG with automatic query rewriting for follow-up questions
- 📌 Citation traceability — each citation links back to the retrieved document, page, and chunk
- 🛡️ Refuses when the answer is not in the documents, shows a HIGH/MEDIUM/LOW grounding confidence score, and warns when a number in the answer is missing from the retrieved text
- 🐛 Retrieval debugger showing vector/BM25/reranker scores behind any answer
- 🧪 Evaluation engine computing real retrieval recall, context precision, faithfulness, citation accuracy, and unanswerable-question detection
- 📊 A/B experiment comparison (e.g. hybrid+reranker vs. vector-only baseline)
- 🔐 JWT authentication with per-user knowledge-base isolation
- ⚡ Rate limiting and multi-layer caching (embeddings, retrieval, FAQ answers)
- 🧩 Pluggable AI providers — Anthropic, OpenAI, or Gemini for LLM and embeddings, switchable via env vars
- 🌙 Responsive dark/light UI with skeleton loaders and toast notifications

## ✨ Features

### 🤖 Grounded Question Answering
- Retrieval-grounded answers with inline `[n]` citation markers
- Click-through source viewer showing the exact retrieved page and passage
- Explicit refusal ("insufficient information") instead of fabricated answers
- Conversational follow-ups with automatic query rewriting from chat history
- Optional agent mode for questions that need more than one step

### 🧭 Agent Mode

Turn on **Agent** next to the message box. Instead of one fixed search, the LLM picks the next action, looks at the result and decides again, for up to 6 steps. The steps are shown above the answer.

| Tool | What it does |
|---|---|
| `search` | Finds passages in all documents or in one chosen document |
| `read_document` | Goes through a whole document, for summaries. Long documents are sampled evenly from start to end |
| `calculate` | Does the arithmetic in Python instead of letting the LLM guess |

What keeps it in check:
- The tools only read, and only the documents of the open knowledge base
- `calculate` accepts plain arithmetic only, and rejects numbers that are not in the documents or the conversation
- It cannot skip the documents: if it tries to answer without searching, the app searches first
- It stops after 6 steps or when it repeats itself
- The last messages of the chat are passed along, so follow-up questions work

To try it, open the demo (it comes with two [fictional policies](backend/app/demo)), turn on **Agent** and ask: *"What does the Silver plan cost a family per year with tax, and how much more is Gold?"*

### 📚 Knowledge Base Management
- Multiple isolated knowledge bases per user
- Drag-and-drop upload with live per-stage processing status (UPLOADING → OCR → CHUNKING → EMBEDDING → INDEXING → COMPLETED)
- Structure-aware chunking (page/section/heading-preserving, configurable size and overlap)

### 🔎 Search & Retrieval
- Raw hybrid search view showing vector, BM25, and combined scores per chunk
- Metadata filtering by document or file type
- Document comparison — structured CHANGED / ADDED / REMOVED / UNCHANGED analysis across two or more documents

### 📝 Content Tools
- Hierarchical map-reduce summarization for long documents (never blindly stuffs a whole document into the LLM)
- Multiple summary modes (executive summary, TL;DR, key points, explain simply)
- Quiz/question generation at easy/medium/hard difficulty, each grounded to a source citation

### 🧪 Developer / Evaluation Tools
- Retrieval debugger: full query → candidates → reranking → final context → answer trace
- Evaluation dataset builder with answerable/unanswerable ground-truth questions
- Metrics computed from live pipeline runs: retrieval recall, context precision, answer faithfulness, citation accuracy, answer relevance, unanswerable detection
- Experiment history and baseline (vector-only, no reranker) comparison runs

### 🔐 Security
- JWT authentication, per-user knowledge-base isolation enforced at the query level
- Documents treated as untrusted data — prompt-injection defenses with an adversarial test suite
- File type/size validation, rate limiting on every LLM-backed endpoint, no client-exposed API keys

## 🏗️ System Architecture

```mermaid
flowchart TD
    UI["React + TypeScript UI"]
    API["FastAPI Backend"]
    Ingestion["Ingestion<br/>(OCR / chunking)"]
    Embeddings["Embeddings<br/>(Gemini / local)"]
    Retrieval["Hybrid Retrieval<br/>(Vector + BM25)"]
    Reranker["Reranker<br/>(Cross-encoder)"]
    LLM["LLM Provider<br/>(Gemini / Anthropic / OpenAI)"]
    DB[("SQLite / PostgreSQL")]
    Vector[("ChromaDB")]
    BM25["BM25<br/>(in-process)"]

    UI -- "REST APIs (JWT)" --> API
    API --> Ingestion
    API --> Embeddings
    API --> Retrieval
    API --> Reranker
    API --> LLM

    Ingestion --> DB
    Embeddings --> Vector
    Retrieval --> Vector
    Retrieval --> BM25
```


## 🛠️ Tech Stack

**Frontend**
- React
- TypeScript
- Vite
- Tailwind CSS
- React Router
- Axios

**Backend**
- Python
- FastAPI
- SQLAlchemy (SQLite / PostgreSQL)
- ChromaDB (vector store)
- rank-bm25 (keyword search)
- PyMuPDF, python-docx, python-pptx, pandas (document processing)
- pytesseract (OCR)

**AI & External Services**
- Gemini API (LLM + embeddings)
- Anthropic API (alternative LLM provider)
- OpenAI API (alternative LLM/embedding provider)
- sentence-transformers (local embedding option)

**Infrastructure**
- Docker / Docker Compose
- GitHub Actions (tests and build)

## 📈 Project Statistics

| Category | Details |
|---|---|
| Architecture | Full-stack, modular RAG pipeline |
| Frontend | React + TypeScript |
| Backend | Python + FastAPI |
| Database | SQLite (dev) / PostgreSQL-ready |
| Vector Store | ChromaDB |
| Authentication | JWT |
| AI Integration | Gemini / Anthropic / OpenAI (pluggable) |
| Retrieval | Hybrid vector + BM25 with optional reranking |
| UI | Tailwind CSS, dark/light mode |

## 📊 Evaluation

Tested on 34 questions about one 21-page scanned PDF: 26 answerable and 8 whose answer is not in the document. The reranker was off in both runs.

| Metric | Hybrid (vector + BM25) | Vector only |
|---|---|---|
| Correct page cited | 25 of 26 | 26 of 26 |
| Answer faithfulness (LLM-judged) | 100% | 96% |
| Unanswerable questions refused | 8 of 8 | 8 of 8 |
| Average response time (local) | 1.3 s | 1.0 s |

The two setups performed about the same: a one-question difference on a set this small is not meaningful. Comparing them properly needs more documents and harder questions. Faithfulness is scored by the same LLM that writes the answers, so treat it as a rough signal.

## 🔧 Problems I Fixed

- **Outdated answers from cache:** after a document was replaced, the app kept returning the old answer. The cache key now includes the current documents and search settings, and evaluation runs skip the cache.
- **Citations opening the wrong source:** the UI matched citation numbers by list position. Each citation now keeps its original excerpt number, and grouped markers like `[2, 3]` work too.
- **Large PDFs failing to process:** embedding requests went over the API's per-minute limit. Batches are now spaced out to stay under it.
- **One of two files uploaded together failing:** right after a restart, both uploads tried to create the vector database at the same moment. Creating it now happens behind a lock.
- **Chat waiting forever:** a Gemini request once never got a reply, and the code had no time limit. Every request now stops after 30 seconds and is tried again, and the user sees a clear message if the AI service stays down.
- **Wrong numbers marked HIGH confidence:** the score only looked at retrieval strength. Answers with a number that is not in the retrieved text are now marked LOW with a warning.

## ⚠️ Known Limitations

- OCR struggles with mathematical formulas in scanned PDFs.
- The grounding score does not verify that an answer is correct. The number check cannot catch wrong wording, and it can flag a correct calculation when agent mode is off.
- The BM25 index is rebuilt for every new query, which will be slow for very large knowledge bases.
- Agent mode is slower and makes more LLM calls than a normal question. The evaluation above does not cover it.

## 📂 Project Structure

```
docurag
│
├── backend
│   ├── app
│   │   ├── api            # route handlers
│   │   ├── demo           # sample documents for the demo account
│   │   ├── core           # config, database, security, caching, rate limiting
│   │   ├── models         # SQLAlchemy models
│   │   ├── schemas        # Pydantic request/response schemas
│   │   └── services
│   │       ├── ingestion      # extraction, OCR, chunking
│   │       ├── embeddings     # pluggable embedding providers
│   │       ├── vectorstore    # ChromaDB wrapper
│   │       ├── retrieval      # BM25, hybrid fusion, reranking, query rewriting
│   │       ├── llm            # pluggable LLM providers
│   │       ├── rag            # prompts, grounding, pipeline, agent and its tools
│   │       ├── processing     # background document pipeline
│   │       └── eval           # evaluation engine
│   ├── scripts            # evaluation question set
│   ├── tests              # automated tests
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend
│   ├── src
│   │   ├── api             # typed API client
│   │   ├── components
│   │   ├── context         # auth, theme
│   │   └── pages
│   └── Dockerfile
│
├── docker-compose.yml
└── README.md
```


## 🚀 Getting Started

### 1️⃣ Clone Repository
```bash
git clone https://github.com/prigya-goyal/docurag.git
cd docurag
```

### 2️⃣ Backend Setup

Scanned PDFs need [Tesseract OCR](https://github.com/tesseract-ocr/tesseract). On Windows: `winget install UB-Mannheim.TesseractOCR`. The Docker image already includes it.

```bash
cd backend
cp .env.example .env

# Configure your environment variables:
# SECRET_KEY
# LLM_PROVIDER (anthropic | openai | gemini)
# GEMINI_API_KEY / ANTHROPIC_API_KEY / OPENAI_API_KEY
# EMBEDDING_PROVIDER (local | openai | gemini)

python -m venv .venv
.venv\Scripts\Activate.ps1   # Windows, or: source .venv/bin/activate on Mac/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Backend runs on:

http://localhost:8000


### 3️⃣ Frontend Setup
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Frontend runs on:

http://localhost:5173


### 4️⃣ Docker (alternative)
```bash
docker compose up --build
```

### 5️⃣ Run the tests
```bash
cd backend
pip install pytest
python -m pytest tests -q
```

## 🔑 Environment Variables

Create a `.env` file inside the `backend` directory. Use a long random `SECRET_KEY` for any public deployment.

```env
SECRET_KEY=
DATABASE_URL=sqlite:///./docurag.db

LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.1-flash-lite

EMBEDDING_PROVIDER=gemini
GEMINI_EMBEDDING_MODEL=gemini-embedding-001

RERANKER_ENABLED=false
```

Set `RERANKER_ENABLED=true` to turn on reranking. It downloads a model on first use and needs more memory.


## ✅ Implemented Features

- ✔ JWT Authentication
- ✔ One-click demo account with sample documents
- ✔ Knowledge base management (create, rename, delete)
- ✔ Multi-format document upload with async processing
- ✔ OCR fallback for scanned PDFs
- ✔ Structure-aware chunking
- ✔ Hybrid retrieval (vector + BM25)
- ✔ Optional cross-encoder reranking
- ✔ Conversational RAG with query rewriting
- ✔ Tool-using agent (search, read, calculate)
- ✔ Citation-grounded answers with source viewer
- ✔ Not-found detection and grounding confidence score
- ✔ Document comparison
- ✔ Hierarchical summarization
- ✔ Quiz question generation
- ✔ Retrieval debugger
- ✔ RAG evaluation engine
- ✔ Experiment A/B comparison
- ✔ Rate limiting & multi-layer caching
- ✔ Dark/light theme
- ✔ Docker support

## 💡 Engineering Highlights

- Modular, provider-agnostic AI architecture (LLM, embeddings, reranker all swappable)
- Clean separation of ingestion, retrieval, reranking, generation, and evaluation
- Prompt-injection resistant design with an adversarial test suite
- Evaluation metrics computed from live pipeline runs
- Automated tests and frontend build on every push with GitHub Actions
- Per-user data isolation enforced at the query level
- RESTful API design with FastAPI + Pydantic validation

## 🚀 Future Enhancements

- Knowledge graph-based retrieval
- Multimodal RAG (charts, tables, images inside PDFs)
- Persistent disk / managed Postgres for production durability
- Celery + Redis for distributed background processing

## 🤝 Contributing

Contributions are welcome!

1. Fork the repository
2. Create your feature branch: `git checkout -b feature-name`
3. Commit your changes: `git commit -m "Add new feature"`
4. Push to GitHub: `git push origin feature-name`
5. Open a Pull Request

## 📜 License

This project is licensed under the MIT License.

## 👩‍💻 Author

**Prigya Goyal**
B.E. Computer Engineering Student

