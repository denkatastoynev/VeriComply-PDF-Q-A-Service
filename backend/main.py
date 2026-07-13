import asyncio
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from llm_client import answer_question
from pdf_parser import chunk_text, extract_text
from vector_store import add_document, document_exists, query_document

# File size limit: reject uploads larger than 20 MB before reading into memory.
_MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB

app = FastAPI(title="VeriComply PDF Q&A Service", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="Natural-language question about the document.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/documents", status_code=201)
async def upload_document(file: UploadFile = File(...)):
    """
    Accept a PDF upload, extract text, chunk it, embed chunks into a
    FAISS index, and return a document_id for subsequent queries.
    """
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=415, detail="Only PDF files are supported.")

    # Guard against oversized uploads before reading the whole file into RAM.
    raw_bytes = await file.read(_MAX_UPLOAD_BYTES + 1)
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum allowed size is {_MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    # 1. Extract text from PDF — run in a thread so the event loop stays free
    #    (pypdf is synchronous/CPU-bound; calling it directly would block all
    #    other requests while the file is being parsed).
    text = await asyncio.to_thread(extract_text, raw_bytes)
    if not text.strip():
        raise HTTPException(
            status_code=422,
            detail="Could not extract any text from the PDF. "
                   "The file may be scanned/image-only.",
        )

    # 2. Split into overlapping chunks (500 chars, 50-char overlap)
    chunks = chunk_text(text, chunk_size=500, overlap=50)

    # 3. Embed chunks and store in FAISS — also CPU-bound (neural net inference),
    #    offloaded to a thread for the same reason as above.
    document_id = str(uuid.uuid4())
    await asyncio.to_thread(add_document, document_id, chunks)

    return {
        "document_id": document_id,
        "filename": file.filename,
        "chunks_indexed": len(chunks),
    }


@app.post("/documents/{document_id}/query")
async def query_document_endpoint(document_id: str, body: QueryRequest):
    """
    Retrieve the top-3 most relevant chunks from the document's FAISS index,
    then pass them as context to Groq (llama-3.1-8b-instant) to generate an answer.
    Falls back to a mock answer when GROQ_API_KEY is not configured.
    """
    if not document_exists(document_id):
        raise HTTPException(
            status_code=404,
            detail=f"Document '{document_id}' not found. Upload it first via POST /documents.",
        )

    # 1. Semantic retrieval — top-3 chunks most relevant to the question
    context_chunks = query_document(document_id, body.question, top_k=3)

    if not context_chunks:
        raise HTTPException(
            status_code=422,
            detail="No relevant content could be retrieved from the document.",
        )

    # 2. LLM generation — Groq Llama3, or mock if key is absent
    answer = answer_question(body.question, context_chunks)

    return {
        "document_id": document_id,
        "question": body.question,
        "answer": answer,
        "context_chunks_used": len(context_chunks),
    }
