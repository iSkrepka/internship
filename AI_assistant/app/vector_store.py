import hashlib
from typing import List, Dict
import chromadb
from fastembed import TextEmbedding
from app.config import CHROMA_DIR, COLLECTION_NAME

_EMBEDDER = None


def get_embedder() -> TextEmbedding:
    global _EMBEDDER
    if _EMBEDDER is None:
        _EMBEDDER = TextEmbedding(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    return _EMBEDDER


class LawVectorStore:
    def __init__(self):
        self.client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def _embed_texts(self, texts: List[str], is_query: bool = False) -> List[List[float]]:
        embedder = get_embedder()
        if is_query:
            return [vec.tolist() for vec in embedder.query_embed(texts)]
        return [vec.tolist() for vec in embedder.embed(texts)]

    def count(self) -> int:
        return self.collection.count()

    def get_indexed_sources(self) -> List[str]:
        data = self.collection.get(include=["metadatas"])
        if not data or not data["metadatas"]:
            return []
        return sorted(list({m.get("source", "Неизвестно") for m in data["metadatas"]}))

    def add_chunks(self, chunks: List[Dict]) -> int:
        if not chunks:
            return 0

        ids = []
        documents = []
        metadatas = []

        for idx, ch in enumerate(chunks):
            raw_id = f"{ch['source']}_{ch['article']}_{idx}_{hashlib.md5(ch['text'].encode('utf-8')).hexdigest()[:8]}"
            ids.append(raw_id)
            documents.append(ch["text"])
            metadatas.append({
                "source": ch["source"],
                "law_title": ch["law_title"],
                "article": ch["article"],
            })

        embeddings = self._embed_texts(documents, is_query=False)
        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        return len(chunks)

    def search(self, query: str, top_k: int = 5) -> List[Dict]:
        if self.count() == 0:
            return []

        query_embedding = self._embed_texts([query], is_query=True)[0]
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self.count()),
            include=["documents", "metadatas", "distances"],
        )

        hits = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            hits.append({
                "text": doc,
                "source": meta.get("source", ""),
                "law_title": meta.get("law_title", ""),
                "article": meta.get("article", ""),
                "score": round(1 - dist, 3),
            })
        return hits

    def reset(self):
        self.client.delete_collection(COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )