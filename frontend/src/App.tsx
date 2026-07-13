import { useState, useRef } from "react";

type Status = "idle" | "uploading" | "ready" | "asking" | "error";

export default function App() {
  const [status, setStatus] = useState<Status>("idle");
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string>("");
  const [question, setQuestion] = useState<string>("");
  const [answer, setAnswer] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string>("");
  const fileInputRef = useRef<HTMLInputElement>(null);

  function handleReset() {
    setStatus("idle");
    setDocumentId(null);
    setFileName("");
    setQuestion("");
    setAnswer("");
    setErrorMsg("");
    // Reset the file input so the same file can be re-uploaded
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setStatus("uploading");
    setErrorMsg("");
    setAnswer("");
    setDocumentId(null);
    setFileName(file.name);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/documents", {
        method: "POST",
        body: formData,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail ?? "Upload failed");
      }
      const data = await res.json();
      setDocumentId(data.document_id);
      setStatus("ready");
    } catch (err) {
      setErrorMsg(String(err));
      setStatus("error");
    }
  }

  async function handleQuery(e: React.FormEvent) {
    e.preventDefault();
    if (!documentId || !question.trim()) return;

    setStatus("asking");
    setErrorMsg("");
    setAnswer("");

    try {
      const res = await fetch(`/documents/${documentId}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail ?? "Query failed");
      }
      const data = await res.json();
      setAnswer(data.answer);
      setStatus("ready");
    } catch (err) {
      setErrorMsg(String(err));
      setStatus("error");
    }
  }

  const isUploading = status === "uploading";
  const isAsking = status === "asking";
  // Keep query section active even while asking, and after an error if we
  // already have a document_id (so the user can retry a different question).
  const hasDocument = (status === "ready" || isAsking || status === "error") && documentId !== null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
      <header>
        <h1 style={{ fontSize: "1.4rem", fontWeight: 700, color: "#1f2328" }}>
          VeriComply — PDF Q&amp;A
        </h1>
        <p style={{ color: "#57606a", marginTop: "0.25rem" }}>
          Upload a compliance document and ask questions about it.
        </p>
      </header>

      {/* Upload card */}
      <section style={card}>
        <h2 style={sectionTitle}>1. Upload a PDF</h2>
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf"
          onChange={handleUpload}
          disabled={isUploading || isAsking}
          style={{ display: "block", marginBottom: "0.75rem" }}
        />
        {isUploading && <p style={muted}>Uploading and processing…</p>}
        {hasDocument && (
          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            <p style={{ color: "#2d6a4f", fontWeight: 500 }}>
              ✓ Ready — <span style={{ fontWeight: 400 }}>{fileName}</span>
            </p>
            <button type="button" onClick={handleReset} style={resetBtn}>
              Upload another
            </button>
          </div>
        )}
      </section>

      {/* Query card */}
      <section style={{ ...card, opacity: hasDocument ? 1 : 0.5 }}>
        <h2 style={sectionTitle}>2. Ask a question</h2>
        <form onSubmit={handleQuery} style={{ display: "flex", gap: "0.5rem" }}>
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. What are the data retention requirements?"
            disabled={!hasDocument || isAsking}
            style={textInput}
          />
          <button
            type="submit"
            disabled={!hasDocument || isAsking || !question.trim()}
            style={submitBtn}
          >
            {isAsking ? "Asking…" : "Ask"}
          </button>
        </form>
      </section>

      {/* Answer card */}
      {answer && (
        <section style={card}>
          <h2 style={sectionTitle}>Answer</h2>
          <p style={{ whiteSpace: "pre-wrap", lineHeight: 1.7 }}>{answer}</p>
        </section>
      )}

      {/* Error */}
      {status === "error" && errorMsg && (
        <div style={{ display: "flex", alignItems: "flex-start", gap: "0.75rem", color: "#b91c1c", background: "#fef2f2", padding: "0.75rem 1rem", borderRadius: 6, border: "1px solid #fecaca" }}>
          <span style={{ flex: 1 }}>{errorMsg}</span>
          {!documentId && (
            <button type="button" onClick={handleReset} style={{ ...resetBtn, color: "#b91c1c", borderColor: "#fca5a5" }}>
              Retry
            </button>
          )}
        </div>
      )}
    </div>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const card: React.CSSProperties = {
  background: "#ffffff",
  border: "1px solid #e5e7eb",
  borderRadius: 8,
  padding: "1.25rem 1.5rem",
};

const sectionTitle: React.CSSProperties = {
  fontSize: "0.95rem",
  fontWeight: 600,
  marginBottom: "0.75rem",
  color: "#1f2328",
};

const muted: React.CSSProperties = {
  color: "#57606a",
  fontSize: "0.875rem",
};

const textInput: React.CSSProperties = {
  flex: 1,
  padding: "0.5rem 0.75rem",
  border: "1px solid #d1d5db",
  borderRadius: 6,
  fontSize: "0.9rem",
  outline: "none",
};

const submitBtn: React.CSSProperties = {
  padding: "0.5rem 1.25rem",
  background: "#3b82d4",
  color: "#fff",
  border: "none",
  borderRadius: 6,
  fontSize: "0.9rem",
  cursor: "pointer",
  fontWeight: 500,
};

const resetBtn: React.CSSProperties = {
  padding: "0.25rem 0.75rem",
  background: "transparent",
  color: "#57606a",
  border: "1px solid #d1d5db",
  borderRadius: 6,
  fontSize: "0.8rem",
  cursor: "pointer",
};
