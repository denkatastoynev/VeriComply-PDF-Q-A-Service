# VeriComply — PDF Q&A Service

> A proof-of-concept AI-powered compliance document Q&A system built for VeriComply Solutions.  
> Upload any PDF (SOC 2 report, ISO 27001 standard, internal policy) and ask natural-language questions about it.

---

## What the app does

Compliance officers spend hours manually searching dense policy documents to answer questions from internal stakeholders and external auditors. This service lets a user:

1. **Upload a PDF** — the backend extracts all text, splits it into overlapping chunks, embeds them with a local sentence-transformer model, and stores the vectors in an in-memory FAISS index keyed by a UUID.
2. **Ask a question** — the question is embedded with the same model, the top-3 most semantically relevant chunks are retrieved from FAISS, and a Groq-hosted Llama 3 model generates a grounded answer using only those excerpts as context.

The whole pipeline follows the **Retrieval-Augmented Generation (RAG)** pattern: retrieve first, then generate — keeping answers factual and traceable to the source document.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          UPLOAD FLOW                                │
│                                                                     │
│  User selects PDF                                                   │
│        │                                                            │
│        ▼                                                            │
│  React UI  ──── POST /documents (multipart/form-data) ────►        │
│                          FastAPI                                    │
│                              │                                      │
│                    pdf_parser.extract_text()                        │
│                         (pypdf)                                     │
│                              │                                      │
│                    pdf_parser.chunk_text()                          │
│                    500 chars, 50-char overlap                       │
│                              │                                      │
│                    vector_store.add_document()                      │
│                    sentence-transformers embed                      │
│                    → FAISS IndexFlatL2 (in-memory)                  │
│                              │                                      │
│                    ◄── { document_id: "uuid" }                      │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                           QUERY FLOW                                │
│                                                                     │
│  User types question                                                │
│        │                                                            │
│        ▼                                                            │
│  React UI  ──── POST /documents/{id}/query (JSON) ────►            │
│                          FastAPI                                    │
│                              │                                      │
│                    vector_store.query_document()                    │
│                    embed question → FAISS search                    │
│                    → top-3 relevant chunks                          │
│                              │                                      │
│                    llm_client.answer_question()                     │
│                    chunks injected into system prompt               │
│                              │                                      │
│                    Groq API  (llama-3.1-8b-instant)                       │
│                              │                                      │
│                    ◄── { answer: "..." }                            │
│                              │                                      │
│        ◄── displayed in UI                                          │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Project structure

```
.
├── backend/
│   ├── main.py            # FastAPI app, route definitions
│   ├── pdf_parser.py      # PDF text extraction + chunking
│   ├── vector_store.py    # FAISS index management + sentence-transformers
│   ├── llm_client.py      # Groq API interaction + mock fallback
│   ├── requirements.txt
│   └── .env.example       # Copy to .env and add your key
├── frontend/
│   ├── src/
│   │   ├── App.tsx        # Single-component UI (upload + query + answer)
│   │   ├── main.tsx       # React entry point
│   │   └── index.css      # Global reset + layout
│   ├── index.html
│   ├── vite.config.ts     # Vite proxy: /documents → localhost:8000
│   ├── tsconfig.json
│   └── package.json
└── README.md
```

---

## Design choices & trade-offs

### FastAPI
Chosen over Flask for its native async support, automatic OpenAPI docs at `/docs`, and Pydantic-backed request validation with zero boilerplate. For a prototype that may grow into a production service, the typed, self-documenting API matters.

### FAISS over ChromaDB
Both are valid in-memory vector stores. FAISS (`faiss-cpu`) was chosen because:
- **Zero infrastructure** — runs entirely in-process, no server to spin up.
- **Single dependency** — one `pip install` with no background daemon.
- **Brief alignment** — the brief explicitly suggests FAISS as the in-memory option.

ChromaDB is the better choice only when persistence across restarts or a client/server split is required. For a proof-of-concept, the extra moving parts are unnecessary complexity.

### sentence-transformers (`all-MiniLM-L6-v2`)
- Runs **fully locally** — no API key, no latency, no cost for the embedding step.
- `all-MiniLM-L6-v2` is 80 MB, produces 384-dimensional vectors, and is well-benchmarked for semantic search on short passages.
- Decouples embedding from the LLM provider: the retrieval quality is independent of whether Groq or a mock is used.

### Groq / Llama 3 (llama-3.1-8b-instant)
- **Groq's LPU inference** is the fastest freely available LLM API — typical response times are under 1 second.
- `llama-3.1-8b-instant` has an 8192-token context window, more than enough for 3 chunks + question.
- If `GROQ_API_KEY` is absent, the code falls back to a mock response that still exercises the full retrieval pipeline, so the architecture can be reviewed without any API credentials.

### Chunking strategy
- **500-character chunks with 50-character overlap** is a deliberate balance:
  - Large enough to contain a complete sentence or clause (compliance text is dense).
  - Small enough that the top-3 chunks fit comfortably inside the LLM context without noise.
  - The 50-character overlap prevents a sentence straddling two chunks from being missed by retrieval.
- Character-level splitting (rather than token-level) was chosen for simplicity and zero additional dependencies.

### Async event loop — offloading CPU-bound work
FastAPI runs on an async event loop. Calling synchronous, CPU-bound functions (PDF parsing with `pypdf`, neural-net inference with `sentence-transformers`) directly from an `async` route would block the loop and stall all other requests while those operations run.

Both heavy operations are therefore offloaded to a thread pool via `asyncio.to_thread()`:

```python
text = await asyncio.to_thread(extract_text, raw_bytes)     # pypdf (I/O + CPU)
await asyncio.to_thread(add_document, document_id, chunks)  # sentence-transformers (CPU)
```

This keeps the event loop responsive and is the standard FastAPI pattern for CPU-bound work.

### Groq client as a module-level singleton
Creating a new `Groq(...)` HTTP client on every query request initialises an `httpx` connection pool each time — wasteful and slow. The client is instead initialised once at module level and reused across all requests:

```python
_client: Groq | None = None

def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=_GROQ_API_KEY)
    return _client
```

### File size guard
Uploads are capped at **20 MB** before the file is read into memory. `file.read(MAX + 1)` reads at most one byte over the limit, so an oversized file never fully loads into RAM. Requests exceeding the limit receive a `413 Request Entity Too Large` response immediately.

### Trade-offs & known limitations
| Area | Current choice | Production alternative |
|---|---|---|
| Storage | In-memory dict, lost on restart | Persist FAISS index to disk or use Pinecone/Weaviate |
| Multi-user | All docs share one process | Add auth + per-user namespacing |
| Image PDFs | Unsupported (returns 422) | Add OCR via `pytesseract` |
| Chunking | Character-based | Token-aware splitting (LangChain `RecursiveCharacterTextSplitter`) |
| Embeddings | Local CPU model | OpenAI `text-embedding-3-small` for higher accuracy |
| Upload limit | 20 MB hard cap | Configurable via env var; streaming multipart for very large files |

---

## Setup & running

### Prerequisites
- Python 3.10+
- Node.js 18+ (for the frontend)

---

### Backend

**1. Create and activate a virtual environment**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
```
> `sentence-transformers` will download the `all-MiniLM-L6-v2` model (~80 MB) on first run.

**3. Configure the Groq API key**
```bash
cp .env.example .env
# Open .env and paste your key:
# GROQ_API_KEY=gsk_...
```
If you leave `GROQ_API_KEY` empty the service still runs — it returns a mock answer so you can verify the full upload → retrieval pipeline without a key.

**4. Start the server**
```bash
uvicorn main:app --reload --port 8000
```

The API is now live at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

---

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. The Vite dev server proxies all `/documents` requests to `http://localhost:8000` automatically.

---

## API reference & curl examples

### Health check
```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

---

### Upload a PDF — `POST /documents`

```bash
curl -X POST http://localhost:8000/documents \
  -F "file=@/path/to/your/document.pdf"
```

**Response `201`:**
```json
{
  "document_id": "a3f1c2e4-7b8d-4e2a-9f0c-1d2e3f4a5b6c",
  "filename": "document.pdf",
  "chunks_indexed": 47
}
```

---

### Ask a question — `POST /documents/{document_id}/query`

```bash
curl -X POST \
  http://localhost:8000/documents/a3f1c2e4-7b8d-4e2a-9f0c-1d2e3f4a5b6c/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the data retention requirements?"}'
```

**Response `200`:**
```json
{
  "document_id": "a3f1c2e4-7b8d-4e2a-9f0c-1d2e3f4a5b6c",
  "question": "What are the data retention requirements?",
  "answer": "According to the document, data must be retained for a minimum of 7 years...",
  "context_chunks_used": 3
}
```

---

### Error responses

| Status | Cause |
|---|---|
| `400` | Empty file uploaded |
| `404` | `document_id` not found (not uploaded, or server restarted) |
| `413` | File exceeds the 20 MB upload limit |
| `415` | Non-PDF file uploaded |
| `422` | PDF contains no extractable text (image-only / scanned) |

---

## End-to-end test (single shell session)

```bash
# 1. Upload a PDF and capture the document_id
DOC_ID=$(curl -s -X POST http://localhost:8000/documents \
  -F "file=@./sample.pdf" | python3 -c "import sys,json; print(json.load(sys.stdin)['document_id'])")

echo "Document ID: $DOC_ID"

# 2. Ask a question
curl -s -X POST "http://localhost:8000/documents/$DOC_ID/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "Summarise the key compliance obligations."}' | python3 -m json.tool
```

---

## AI assistant usage

This project was built with the assistance of **IBM Bob** (powered by Claude), used interactively throughout the entire development session.

### How AI was used

| Phase | What was prompted | What was reviewed/changed manually |
|---|---|---|
| **Architecture** | Asked for advice on tool selection (FAISS vs ChromaDB, Groq vs OpenAI, plain HTML vs React) | Final technology decisions made by the developer based on the trade-off explanation |
| **Scaffolding** | Generated initial file structure: `main.py`, `pdf_parser.py`, `vector_store.py`, `llm_client.py`, `requirements.txt`, all frontend files | File names and module boundaries chosen by the developer |
| **`POST /documents`** | Prompted to implement PDF upload, text extraction, chunking, and FAISS indexing | Error handling codes (`415`, `422`) reviewed and confirmed |
| **`POST /documents/{id}/query`** | Prompted to implement semantic retrieval + Groq API call with mock fallback | System prompt template reviewed and adjusted |
| **Frontend** | Prompted to build `App.tsx` with upload, query, loading states, and error handling | Reset/retry UX flow added after reviewing the generated output |
| **README** | Prompted with explicit section requirements | All technical claims verified against the actual code |

### Conversation log

The full AI assistant conversation log is committed to this repository as required by the brief.  
See: `ai-conversation-log.md` (exported from IBM Bob session).

> **Note:** All generated code was read, understood, and verified by the developer before inclusion. The developer can explain every design decision and line of code in detail.
