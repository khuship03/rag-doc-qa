from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    openai_api_key: str
    pinecone_api_key: str
    pinecone_index_name: str = "rag-doc-qa"

    embedding_model: str = "text-embedding-3-small"
    chat_model: str = "gpt-4o-mini"

    chunk_size: int = 800
    chunk_overlap: int = 120
    retrieval_k: int = 4

    class Config:
        env_file = ".env"


settings = Settings()
