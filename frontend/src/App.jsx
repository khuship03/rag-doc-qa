import { useState } from "react";
import { streamQuery } from "./api";

export default function App() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState([]);
  const [latencyMs, setLatencyMs] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!question.trim() || loading) return;

    setLoading(true);
    setError(null);
    setAnswer("");
    setCitations([]);
    setLatencyMs(null);

    try {
      await streamQuery(question, (event) => {
        if (event.type === "citations") setCitations(event.citations);
        else if (event.type === "token") setAnswer((prev) => prev + event.token);
        else if (event.type === "done") setLatencyMs(event.latency_ms);
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <h1>Nimbusly Doc Q&amp;A</h1>
      <p className="subtitle">Ask a question about the internal knowledge base.</p>

      <form onSubmit={handleSubmit} className="query-form">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. How many days of PTO do employees get?"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? "Thinking..." : "Ask"}
        </button>
      </form>

      {error && <p className="error">Error: {error}</p>}

      {(answer || loading) && (
        <div className="answer-card">
          <h2>Answer</h2>
          <p className="answer-text">{answer || "..."}</p>
          {latencyMs !== null && <p className="latency">Answered in {latencyMs} ms</p>}
        </div>
      )}

      {citations.length > 0 && (
        <div className="citations-card">
          <h2>Sources</h2>
          <ul>
            {citations.map((c) => (
              <li key={c.n}>
                <strong>[{c.n}]</strong> {c.source} — <span className="excerpt">{c.text}...</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
