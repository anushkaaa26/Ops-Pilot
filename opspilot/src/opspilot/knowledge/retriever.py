from pathlib import Path
from typing import List, Dict, Any
import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class HybridKnowledgeAssistant:
    """Hybrid BM25 + Dense Vector Retrieval with Reciprocal Rank Fusion and mandatory citations."""

    def __init__(self, runbooks_dir: Path = Path("data/runbooks"), refusal_threshold: float = 0.18) -> None:
        self.refusal_threshold = refusal_threshold
        self.chunks: List[Dict[str, str]] = []
        self._load_runbooks(runbooks_dir)
        tokenized = [c["text"].lower().split() for c in self.chunks]
        self.bm25 = BM25Okapi(tokenized)
        self.vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        self.dense_matrix = self.vec.fit_transform([c["text"] for c in self.chunks])

    def _load_runbooks(self, runbooks_dir: Path) -> None:
        for path in sorted(runbooks_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            self.chunks.append({"chunk_id": path.stem, "source": path.name, "text": text})

    def search(self, query: str, mode: str = "hybrid_rerank", top_k: int = 5) -> List[Dict[str, Any]]:
        bm25_scores = self.bm25.get_scores(query.lower().split())
        q_vec = self.vec.transform([query])
        dense_scores = cosine_similarity(q_vec, self.dense_matrix).flatten()

        if mode == "bm25":
            scores = bm25_scores / (np.max(bm25_scores) + 1e-9)
        elif mode == "dense":
            scores = dense_scores
        else:
            # Reciprocal Rank Fusion (RRF) + Cross-overlap boost
            bm25_ranks = np.argsort(np.argsort(-bm25_scores))
            dense_ranks = np.argsort(np.argsort(-dense_scores))
            rrf = 1.0 / (60.0 + bm25_ranks) + 1.0 / (60.0 + dense_ranks)
            scores = rrf * 30.0 * (0.5 + 0.5 * dense_scores)
            if mode == "hybrid_rerank":
                q_terms = set(query.lower().split())
                overlap = np.array([len(q_terms.intersection(set(c["text"].lower().split()))) * 0.08 for c in self.chunks])
                scores = scores + overlap

        ranked_idx = np.argsort(-scores)[:top_k]
        return [
            {
                "chunk_id": self.chunks[i]["chunk_id"],
                "source": self.chunks[i]["source"],
                "score": round(float(scores[i]), 4),
                "text": self.chunks[i]["text"],
            }
            for i in ranked_idx
        ]

    def ask(self, query: str) -> Dict[str, Any]:
        hits = self.search(query, mode="hybrid_rerank", top_k=3)
        if not hits or hits[0]["score"] < self.refusal_threshold:
            return {
                "refused": True,
                "answer": "no relevant runbook found",
                "citations": [],
                "top_score": hits[0]["score"] if hits else 0.0,
            }
        top = hits[0]
        return {
            "refused": False,
            "answer": f"Based on [{top['source']}], follow the standard triage steps and verify upstream dependencies.",
            "citations": [h["source"] for h in hits[:2]],
            "top_score": top["score"],
        }
