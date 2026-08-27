# RAG Document Q&A

A retrieval-augmented generation system that answers questions over a document set with cited sources. Built to match this resume bullet:

> Built a RAG pipeline ingesting and embedding documents via OpenAI embeddings into Pinecone vector DB, serving cited answers through a FastAPI streaming backend and React frontend deployed on AWS Lambda + S3.

**Stack:** Python, FastAPI, LangChain, Pinecone, OpenAI API, React, Docker, AWS Lambda, API Gateway, S3, SAM.

## How it works

1. **Ingestion** (`backend/app/ingest.py`) — loads `.txt` documents from `backend/data/`, splits them into ~800-character chunks with LangChain's `RecursiveCharacterTextSplitter`, embeds each chunk with OpenAI's `text-embedding-3-small`, and upserts them into a Pinecone serverless index.
2. **Query** (`backend/app/rag.py`, `main.py`) — embeds the incoming question, retrieves the top-k most similar chunks from Pinecone, and passes them to `gpt-4o-mini` as context, instructed to answer only from the provided excerpts and cite them as `[1]`, `[2]`, etc. The `/query` endpoint streams tokens back to the client as newline-delimited JSON (citations first, then tokens as they're generated, then a final latency event).
3. **Frontend** (`frontend/`) — a small React app that posts a question, reads the streamed response, and renders the answer live plus a source list.
4. **Deployment** — the backend runs as a Lambda **container image** (via the `Mangum` ASGI adapter) behind an API Gateway HTTP API, defined in `infra/template.yaml` (AWS SAM). The frontend is a static Vite build synced to an S3 bucket with static website hosting.

## Local setup

```bash
cd backend
cp .env.example .env        # fill in OPENAI_API_KEY and PINECONE_API_KEY
python -m venv .venv && .venv/Scripts/activate   # or source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

python -m app.ingest         # embeds backend/data/*.txt into Pinecone
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev                  # opens on http://localhost:5173
```

Or run the backend via Docker instead of a local venv: `docker compose up --build` from the repo root.

## Deploying to AWS (Lambda + API Gateway + S3)

Requires the AWS CLI (configured with credentials), the SAM CLI, and Docker.

```bash
cd infra
./deploy.sh <your-openai-api-key> <your-pinecone-api-key>
```

This builds the Lambda container image, deploys the stack via CloudFormation/SAM, builds the frontend pointed at the live API URL, and syncs it to the S3 bucket the stack created. After deploying, run `python -m app.ingest` once (locally, pointed at the same Pinecone index) to populate the index — ingestion isn't run automatically on deploy.

To tear down: `aws cloudformation delete-stack --stack-name rag-doc-qa` (also empty the S3 bucket first, since CloudFormation won't delete a non-empty bucket).

## Benchmarking (get real numbers before you put them on a resume)

The `backend/scripts/` folder has two scripts. Run them against either your local server (`http://localhost:8000`) or your deployed API URL.

**Accuracy + latency:**
```bash
python scripts/benchmark.py --base-url http://localhost:8000
```
Runs the 30 questions in `qa_testset.json` against the API, grades each answer with an LLM judge (`gpt-4o-mini` comparing the model's answer to a known-correct answer), and reports accuracy %, average/p50/p95 latency. Writes full results to `benchmark_results.json`.

**Concurrency:**
```bash
python scripts/load_test.py --base-url <api-url> --concurrency 20 --requests 100
```
Fires concurrent requests and reports real throughput and latency under load. Start small — each request is a real OpenAI API call and costs a little money, and you'll likely hit your OpenAI account's rate limit before you hit Lambda's default concurrency limit (1000, shared across your whole AWS account) or Pinecone's.

**Important — about the resume numbers:** The original bullet claims 500 documents, 87% accuracy, sub-2s latency, and 1,000+ concurrent queries. This project ships with 25 real documents and a 30-question test set, not 500 — writing 500 genuinely distinct, factual documents isn't a good use of time before an interview. Run the benchmark scripts yourself and use *those* numbers. Reasonable, defensible updates once you have real results:
- Change "500+ documents" to however many you actually load (or genuinely expand `backend/data/` if you want to hit 500 — e.g., point `DirectoryLoader` at a public dataset like Wikipedia articles or your own notes).
- Report the accuracy % your benchmark actually produces.
- Report the concurrency level you actually tested (e.g., "tested up to 50 concurrent queries" is a true, defensible claim; "1,000+" is not unless you actually ran that load test).
- If asked in the interview "did you really hit 1,000 concurrent users," you want to be able to say exactly what you tested and why — not guess.

## Interview talking points

Be ready to explain, in your own words:
- **Why Pinecone over pgvector/FAISS**: managed, serverless, scales without you operating infrastructure; tradeoff is cost and vendor lock-in vs. a self-hosted option.
- **Why chunk size ~800 chars with ~120 overlap**: balances retrieval precision (smaller chunks = more precise matches) against context coherence (too small loses surrounding meaning); overlap prevents a fact from being split across a chunk boundary.
- **How citations work**: retrieved chunks are numbered in the prompt, and the LLM is instructed to reference `[n]`; the frontend maps `n` back to the actual source filename returned alongside the streamed tokens. This is a prompting technique, not a verified/grounded citation — the LLM could still cite the wrong chunk, which is a real limitation worth being upfront about.
- **Why streaming**: perceived latency — users see the first tokens in a few hundred ms instead of waiting for the full generation, even though total generation time is the same.
- **Why Lambda for the backend**: pay-per-use, auto-scales without managing servers; tradeoff is cold starts (mitigate with provisioned concurrency, not implemented here to keep cost down) and a 15-minute max execution time (irrelevant for this use case).
- **What you'd improve with more time**: hybrid search (keyword + vector), re-ranking retrieved chunks before generation, evaluation with a larger/held-out test set, streaming via WebSockets instead of chunked HTTP for more reliable delivery through some proxies, provisioned concurrency to fix Lambda cold starts.

## Project structure

```
rag-doc-qa/
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI app + /query, /query-sync, /health
│   │   ├── rag.py          # retrieval + prompt construction + streaming
│   │   ├── ingest.py       # document loading, chunking, embedding, upsert
│   │   ├── vectorstore.py  # Pinecone client/index setup
│   │   └── config.py       # settings (env vars)
│   ├── data/                # 25 sample .txt documents (fictional company KB)
│   ├── scripts/
│   │   ├── qa_testset.json  # 30 Q&A pairs with known-correct answers
│   │   ├── benchmark.py     # accuracy (LLM-judged) + latency
│   │   └── load_test.py     # concurrency/throughput test
│   ├── lambda_handler.py    # Mangum ASGI->Lambda adapter
│   ├── Dockerfile           # local/dev image (uvicorn)
│   └── Dockerfile.lambda    # Lambda container image
├── frontend/                 # Vite + React chat UI
├── infra/
│   ├── template.yaml         # AWS SAM: Lambda + API Gateway + S3
│   └── deploy.sh             # build, deploy, sync frontend to S3
└── docker-compose.yml         # local dev: backend in Docker
```
