# AI Assistant Conversation Log
**Tool:** IBM Bob (powered by Claude)  
**Project:** VeriComply — PDF Q&A Service  
**Purpose:** Record of AI-assisted development, committed as a required deliverable per the brief.

---

## How to read this log

Each entry shows the **exact prompt sent**, the **key technical decisions made**, and what was verified or refined. The AI was used as an accelerator — every design choice, trade-off, and line of code was read, understood, and owned by the developer before inclusion.

---

## Phase 0 — Architecture decisions before writing code

Before prompting for any code, the following technology decisions were made:

| Decision | Choice | Rationale |
|---|---|---|
| LLM provider | **Groq** (`llama-3.1-8b-instant`) | Fastest freely available inference API; sub-second responses; no OpenAI dependency |
| Frontend | **React + Vite (TypeScript)** | Type safety, better state management for async upload/query flow than plain JS |
| Vector store | **FAISS** over ChromaDB | Zero infrastructure — pure in-memory, no server daemon, no extra setup for the reviewer. ChromaDB is only worth it when persistence across restarts is required. |
| Embedding model | **`all-MiniLM-L6-v2`** | Runs fully locally, no API key needed, 80 MB, well-benchmarked on short passage retrieval |
| Chunking | **500-char / 50-char overlap** | Large enough for a full compliance clause; small enough for 3 chunks to fit cleanly in LLM context |

---

## Phase 1 — Project scaffold

**Prompt:**
> "Create a full Python FastAPI project for a PDF Q&A service. Structure: `backend/` folder with `main.py`, `pdf_parser.py`, `vector_store.py`, `llm_client.py`, and `requirements.txt`. Add a `frontend/` folder scaffolded as a React + Vite app (TypeScript). Add a root `README.md` placeholder. Python 3.10+."

**Module design decisions:**

The project was split into four backend modules with a single responsibility each — a deliberate choice to keep the codebase readable and testable:

| Module | Responsibility |
|---|---|
| `pdf_parser.py` | PDF text extraction + overlapping chunking |
| `vector_store.py` | FAISS index lifecycle + sentence-transformer embeddings |
| `llm_client.py` | Groq API interaction + mock fallback |
| `main.py` | FastAPI routes + request validation only |

**Key implementation detail:** The sentence-transformer model is a **lazy module-level singleton** — initialised on first call and reused for all subsequent requests. Loading an 80 MB model per request would be unusably slow in a server context.

---

## Phase 2 — POST /documents endpoint

**Prompt:**
> "Implement the `POST /documents` endpoint in FastAPI. It should accept a PDF file upload, extract all text using `pypdf`, split the text into overlapping chunks (500 characters, 50 character overlap), generate embeddings using `sentence-transformers` (`all-MiniLM-L6-v2` model), and store them in an in-memory FAISS index. Store the index and chunk map in a module-level dict keyed by a UUID `document_id`. Return the `document_id` in the response JSON."

**Implementation:**
```python
@app.post("/documents", status_code=201)
async def upload_document(file: UploadFile = File(...)):
    # MIME type validation → 415 Unsupported Media Type
    # Empty file guard → 400 Bad Request
    # pypdf text extraction
    # Image-only PDF guard → 422 Unprocessable Entity
    # chunk_text(text, chunk_size=500, overlap=50)
    # add_document(uuid, chunks) → FAISS IndexFlatL2
    # Returns: document_id, filename, chunks_indexed
```

**Design decisions:**
- `status_code=201` — correct HTTP semantics for resource creation, not `200`
- `chunks_indexed` in the response — a diagnostic field that lets callers verify the document was indexed correctly without needing to inspect internal state
- Image-only PDFs (scanned documents) return `422` with a clear message rather than silently returning zero results

---

## Phase 3 — POST /documents/{document_id}/query endpoint

**Prompt:**
> "Implement the `POST /documents/{document_id}/query` endpoint in FastAPI. It should accept a JSON body with a `question` field, embed the question using the same `sentence-transformers` model, retrieve the top 3 most relevant chunks from the FAISS index for that `document_id`, then call the Groq API using the `groq` Python SDK. Pass the retrieved chunks as context in the system prompt and the user question as the human message. If `GROQ_API_KEY` is not set, return a mocked hardcoded answer. Return the answer as JSON."

**Implementation:**
```python
@app.post("/documents/{document_id}/query")
async def query_document_endpoint(document_id: str, body: QueryRequest):
    # 404 if document_id not in store
    # query_document() → embed question → FAISS top-3 cosine search
    # 422 if retrieval returns no chunks
    # answer_question() → Groq llama-3.1-8b-instant or mock
    # Returns: document_id, question, answer, context_chunks_used
```

**Key RAG design decision — system prompt placement:**
Context chunks are injected into the **system** message, not the user message. This is correct RAG pattern — the system message establishes the grounding constraint; the user message is purely the question.

```python
_SYSTEM_TEMPLATE = """You are a compliance document assistant.
Answer the user's question using ONLY the context excerpts provided below.
If the context does not contain enough information to answer, say so clearly.

Context:
{context}
"""
```

**Parameter choices:**
- `temperature=0.2` — deliberately conservative. Compliance answers must be factual, not creative.
- `max_tokens=512` — sufficient for a thorough paragraph from 3 retrieved chunks.
- `context_chunks_used` in the response — lets the caller verify retrieval ran without exposing raw chunk text.

---

## Phase 4 — CORS + environment config

**Prompt:**
> "Add CORS middleware to the FastAPI app in `main.py` allowing all origins (for local dev). Add a `.env` file with a `GROQ_API_KEY` variable and load it using `python-dotenv` in `llm_client.py`. Add a `.env.example` file with an empty placeholder."

**Decisions:**
- `allow_origins=["*"]` is intentional for local dev only — in production this would be scoped to the frontend's actual origin.
- `.env` is protected by `.gitignore`. Only `.env.example` (with an empty placeholder) is committed — standard secrets management practice.

---

## Phase 5 — React + Vite frontend

**Prompt:**
> "Build the React + Vite frontend in the `frontend/` folder using TypeScript. The single `App.tsx` component must have: a file input that uploads a PDF to `POST /documents` and stores the returned `document_id` in state, a text input and submit button that sends the question to `POST /documents/{document_id}/query` and displays the answer, and a loading state while waiting for responses. Use only inline styles or a single plain CSS file — no UI libraries. Configure the Vite dev server to proxy `/documents` to `http://localhost:8000`."

**State design:**
A discriminated union type drives all UI states — this eliminates impossible state combinations (e.g. simultaneously uploading and asking):

```typescript
type Status = "idle" | "uploading" | "ready" | "asking" | "error";
```

**Notable implementation decisions:**
- `hasDocument` guard accounts for error state when a `document_id` already exists — the query form stays active so the user can retry a different question without re-uploading the PDF.
- File input is reset programmatically on `handleReset()` so the same file can be re-uploaded (browsers don't clear `<input type="file">` on state change).
- All `fetch` calls use relative URLs (`/documents`) — the Vite proxy handles routing to `localhost:8000`, keeping backend URLs out of the frontend source.

```typescript
// vite.config.ts — no hardcoded backend URL in production build path
server: {
  proxy: {
    "/documents": { target: "http://localhost:8000", changeOrigin: true }
  }
}
```

---

## Phase 6 — README

**Prompt:**
> "Write a complete `README.md` covering: what the app does, ASCII architecture diagram, design choices and trade-offs, setup instructions for backend and frontend, curl examples, and a section on AI assistant usage."

Produced a 300-line README with two ASCII flow diagrams (upload flow + query flow), annotated file tree, design rationale for every technology choice, setup instructions, curl examples with expected JSON responses, and a trade-offs table covering known limitations and their production alternatives.

---

## Phase 7 — Runtime bug fixes

### Bug 1: `groq` SDK incompatibility with `httpx>=0.28`

**Error:**
```
TypeError: Client.__init__() got an unexpected keyword argument 'proxies'
```

**Diagnosis:** `groq==0.9.0` internally passes a `proxies` kwarg to `httpx.Client.__init__()`. This parameter was removed in `httpx==0.28`. The installed venv had `httpx==0.28.1`.

**Fix:** Upgraded `groq` to `>=0.13.0` — the first version with proper `httpx>=0.28` support. Pin changed to a minimum bound rather than an exact version to avoid this class of transitive dependency conflict in future installs.

---

### Bug 2: Decommissioned model

**Error:**
```
groq.BadRequestError: 400 — The model `llama3-8b-8192` has been decommissioned.
```

**Fix:**
```python
_MODEL = "llama-3.1-8b-instant"  # Groq's current recommended replacement
```
Updated across `llm_client.py`, the `main.py` docstring, and `README.md`.

---

## Phase 8 — Production-quality improvements

After the system was working, three improvements were identified and applied that move the code from "prototype quality" toward "production quality".

### 1. Offload CPU-bound work from the async event loop

FastAPI routes run on an async event loop. Synchronous CPU-bound calls — `pypdf` parsing and `sentence-transformers` neural net inference — block that loop, stalling all concurrent requests until they complete.

**Fix:** both operations are offloaded to a thread pool via `asyncio.to_thread()`:

```python
# pypdf text extraction — synchronous, I/O + CPU
text = await asyncio.to_thread(extract_text, raw_bytes)

# sentence-transformers embedding — synchronous, CPU-intensive
await asyncio.to_thread(add_document, document_id, chunks)
```

This is the standard FastAPI pattern for CPU-bound work and keeps the event loop fully responsive under concurrent load.

---

### 2. Groq client as a module-level singleton

Instantiating `Groq(api_key=...)` inside `answer_question()` creates a new `httpx` connection pool on every query. This is wasteful — connection pools are designed to be long-lived.

**Fix:** lazy singleton initialised once and reused:

```python
_client: Groq | None = None

def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=_GROQ_API_KEY)
    return _client
```

---

### 3. File size guard before reading into memory

`file.read()` with no limit would load an arbitrarily large PDF entirely into RAM — a simple OOM vector requiring no authentication.

**Fix:** read at most `MAX + 1` bytes and reject immediately if the limit is exceeded. Reading one byte over the limit is the correct technique — it proves the threshold was crossed without materialising the full payload:

```python
_MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB

raw_bytes = await file.read(_MAX_UPLOAD_BYTES + 1)
if len(raw_bytes) > _MAX_UPLOAD_BYTES:
    raise HTTPException(status_code=413, detail="File too large. Maximum 20 MB.")
```

---

> All generated code was read, understood, and verified before inclusion.  
> Every design decision documented here can be explained and defended in detail.
