const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

/**
 * Streams a query response from the backend, calling onEvent for each
 * newline-delimited JSON event: {type: "citations"|"token"|"done", ...}
 */
export async function streamQuery(question, onEvent) {
  const res = await fetch(`${API_BASE}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

  if (!res.ok || !res.body) {
    throw new Error(`Request failed: ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // keep the last (possibly incomplete) line

    for (const line of lines) {
      if (line.trim()) onEvent(JSON.parse(line));
    }
  }
}
