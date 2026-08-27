import time

from app.rag import _build_prompt, SYSTEM_PROMPT
from app.vectorstore import get_embeddings, get_vectorstore
from app.config import settings
from langchain_openai import ChatOpenAI

Q = "How many days of PTO do full-time employees accrue per year?"

t0 = time.perf_counter()
emb = get_embeddings()
vec = emb.embed_query(Q)
t1 = time.perf_counter()
print(f"Embedding call: {(t1 - t0) * 1000:.0f}ms")

vs = get_vectorstore()
t2 = time.perf_counter()
chunks = vs.similarity_search(Q, k=settings.retrieval_k)
t3 = time.perf_counter()
print(f"Pinecone similarity_search: {(t3 - t2) * 1000:.0f}ms")

llm = ChatOpenAI(model=settings.chat_model, api_key=settings.openai_api_key, streaming=True)
prompt = _build_prompt(Q, chunks)
t4 = time.perf_counter()
first_token_time = None
for chunk in llm.stream([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]):
    if chunk.content and first_token_time is None:
        first_token_time = time.perf_counter()
        break
print(f"LLM time-to-first-token: {(first_token_time - t4) * 1000:.0f}ms")
print(f"Total (embed+retrieve+ttft): {(first_token_time - t0) * 1000:.0f}ms")
