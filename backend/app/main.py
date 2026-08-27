import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.rag import answer, stream_answer

app = FastAPI(title="RAG Document Q&A")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/query")
def query(req: QueryRequest):
    """Streams the answer as newline-delimited JSON (SSE-style) so the
    frontend can render tokens as they arrive."""

    async def event_stream():
        async for event in stream_answer(req.question):
            yield json.dumps(event) + "\n"

    return StreamingResponse(event_stream(), media_type="application/x-ndjson")


@app.post("/query-sync")
def query_sync(req: QueryRequest):
    """Non-streaming endpoint used by the benchmark/load-test scripts."""
    return answer(req.question)
