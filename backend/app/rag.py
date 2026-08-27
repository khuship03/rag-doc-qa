import time
from collections.abc import AsyncIterator
from functools import lru_cache

from langchain_openai import ChatOpenAI

from app.config import settings
from app.vectorstore import get_vectorstore

SYSTEM_PROMPT = (
    "You are a document Q&A assistant. Answer the question using ONLY the "
    "provided context excerpts. Cite sources inline like [1], [2] matching "
    "the excerpt numbers. If the context does not contain the answer, say "
    "you don't know instead of guessing."
)


def _build_prompt(question: str, chunks) -> str:
    excerpts = "\n\n".join(
        f"[{i + 1}] (source: {c.metadata.get('source', 'unknown')})\n{c.page_content}"
        for i, c in enumerate(chunks)
    )
    return f"Context excerpts:\n{excerpts}\n\nQuestion: {question}\n\nAnswer:"


def retrieve(question: str, k: int | None = None):
    vectorstore = get_vectorstore()
    return vectorstore.similarity_search(question, k=k or settings.retrieval_k)


@lru_cache
def get_streaming_llm() -> ChatOpenAI:
    return ChatOpenAI(model=settings.chat_model, api_key=settings.openai_api_key, streaming=True)


@lru_cache
def get_llm() -> ChatOpenAI:
    return ChatOpenAI(model=settings.chat_model, api_key=settings.openai_api_key)


async def stream_answer(question: str) -> AsyncIterator[dict]:
    """Yields dicts of {type: 'citations'|'token'|'done', ...} for SSE streaming."""
    start = time.perf_counter()
    chunks = retrieve(question)

    citations = [
        {"n": i + 1, "source": c.metadata.get("source", "unknown"), "text": c.page_content[:200]}
        for i, c in enumerate(chunks)
    ]
    yield {"type": "citations", "citations": citations}

    llm = get_streaming_llm()
    prompt = _build_prompt(question, chunks)

    async for chunk in llm.astream(
        [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
    ):
        if chunk.content:
            yield {"type": "token", "token": chunk.content}

    yield {"type": "done", "latency_ms": round((time.perf_counter() - start) * 1000, 1)}


def answer(question: str) -> dict:
    """Non-streaming helper used by the benchmark script."""
    start = time.perf_counter()
    chunks = retrieve(question)
    llm = get_llm()
    prompt = _build_prompt(question, chunks)
    result = llm.invoke(
        [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
    )
    return {
        "answer": result.content,
        "citations": [c.metadata.get("source", "unknown") for c in chunks],
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
    }
