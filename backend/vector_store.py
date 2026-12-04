import logging
import threading

import chromadb

logger = logging.getLogger("zenex.vector")

VECTOR_DB_PATH = "vector_db"
MODEL_NAME = "all-MiniLM-L6-v2"
COLLECTION_NAME = "file_chunks"
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 100
EMBED_BATCH_SIZE = 32

_lock = threading.Lock()
_client = None
_collection = None
_embedder = None


def _load():
    """Loads the database and the local embedding model once, on first use."""
    global _client, _collection, _embedder

    with _lock:
        if _collection is None:
            from sentence_transformers import SentenceTransformer

            _client = chromadb.PersistentClient(path=VECTOR_DB_PATH)
            _collection = _client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            _embedder = SentenceTransformer(MODEL_NAME)
            logger.info("Vector store ready | Model=%s", MODEL_NAME)

    return _collection, _embedder


def chunk_text(text):
    """Splits text into overlapping pieces so sentences at the edges are kept."""
    chunks = []
    start = 0

    while start < len(text):
        piece = text[start:start + CHUNK_SIZE].strip()
        if piece:
            chunks.append(piece)
        start += CHUNK_SIZE - CHUNK_OVERLAP

    return chunks


def _file_filter(user_id, file_id):
    return {"$and": [{"user_id": int(user_id)}, {"file_id": int(file_id)}]}


def is_indexed(user_id, file_id):
    """True if this user's file already has chunks in the index."""
    collection, _ = _load()
    result = collection.get(where=_file_filter(user_id, file_id), limit=1)
    return len(result.get("ids", [])) > 0


def index_file(user_id, file_id, text):
    """Embeds a file's chunks locally and stores them for this user only."""
    chunks = chunk_text(text or "")
    if not chunks:
        return 0

    collection, embedder = _load()

    vectors = embedder.encode(
        chunks,
        normalize_embeddings=True,
        batch_size=EMBED_BATCH_SIZE,
        show_progress_bar=False,
    ).tolist()

    ids = [f"{user_id}:{file_id}:{i}" for i in range(len(chunks))]
    metadatas = [
        {"user_id": int(user_id), "file_id": int(file_id), "chunk_index": i}
        for i in range(len(chunks))
    ]

    collection.upsert(
        ids=ids,
        embeddings=vectors,
        documents=chunks,
        metadatas=metadatas,
    )

    logger.info("Indexed file | File=%s | Chunks=%s", file_id, len(chunks))
    return len(chunks)


def search_file(user_id, file_id, question, top_k=4):
    """Returns the chunks from this user's file that best match the question."""
    collection, embedder = _load()

    query_vector = embedder.encode(
        [question],
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()

    result = collection.query(
        query_embeddings=query_vector,
        n_results=top_k,
        where=_file_filter(user_id, file_id),
    )

    documents = result.get("documents", [[]])[0]
    return "\n...\n".join(documents)


def delete_file(user_id, file_id):
    """Removes a file's chunks, for example when the user deletes the file."""
    collection, _ = _load()
    collection.delete(where=_file_filter(user_id, file_id))