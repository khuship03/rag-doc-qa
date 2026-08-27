"""Loads documents from backend/data, chunks them, embeds them, and upserts into Pinecone.

Run directly: `python -m app.ingest`
"""

import sys
from pathlib import Path

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings
from app.vectorstore import get_vectorstore

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_documents():
    loader = DirectoryLoader(
        str(DATA_DIR),
        glob="**/*.txt",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )
    docs = loader.load()
    for doc in docs:
        doc.metadata["source"] = Path(doc.metadata["source"]).name
    return docs


def chunk_documents(docs):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    return splitter.split_documents(docs)


def main():
    docs = load_documents()
    if not docs:
        print(f"No .txt documents found in {DATA_DIR}", file=sys.stderr)
        sys.exit(1)

    chunks = chunk_documents(docs)
    print(f"Loaded {len(docs)} documents -> {len(chunks)} chunks")

    vectorstore = get_vectorstore()
    vectorstore.add_documents(chunks)
    print(f"Upserted {len(chunks)} chunks into Pinecone index '{settings.pinecone_index_name}'")


if __name__ == "__main__":
    main()
