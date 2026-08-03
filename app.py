"""
Part 2 proof of concept: a small REST API in front of the search engines.

This is one component of the larger scale design described in PART2_SCALE.md,
namely the query service layer. It shows how the search from Part 1 and Part 3
would be exposed to the rest of a system as a simple HTTP service.

In the spirit of a proof of concept this is deliberately small. The BM25 engine
is built at startup because it is cheap. The semantic engine is built lazily on
the first semantic request, so the server starts instantly and only pays the
model cost if someone actually asks for semantic search.

Run it:
  pip install fastapi uvicorn
  uvicorn app:app --reload
Then open http://127.0.0.1:8000/docs for an interactive page, or try:
  http://127.0.0.1:8000/search?q=airless+tire&mode=semantic
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))

from loader import load_patents
from search import SearchEngine

# Loaded once at import so both the server and the offline test share it.
PATENTS = load_patents(os.path.join(HERE, "data"))
BM25 = SearchEngine(PATENTS)

# Filled in lazily the first time a semantic search is requested.
_SEMANTIC = None


def get_semantic():
    """Build the semantic engine on first use so startup stays fast."""
    global _SEMANTIC
    if _SEMANTIC is None:
        from semantic import SemanticSearchEngine
        cache = os.path.join(HERE, "embeddings_cache.npy")
        _SEMANTIC = SemanticSearchEngine(PATENTS, cache_path=cache)
    return _SEMANTIC


def run_search(q, mode="bm25", k=5, classification=None, keyword=None, title=None):
    """
    The core search logic, kept separate from the web layer so it can be tested
    on its own. Returns a list of result dicts.
    """
    if mode == "semantic":
        return get_semantic().search(q, top_k=k)
    return BM25.search(
        q, top_k=k, classification=classification, keyword=keyword, title=title
    )


# The web layer below is thin boilerplate over run_search.
try:
    from fastapi import FastAPI

    app = FastAPI(title="Patent Search API", description="Proof of concept query service.")

    @app.get("/health")
    def health():
        return {"status": "ok", "patents_indexed": len(PATENTS)}

    @app.get("/search")
    def search(q: str, mode: str = "bm25", k: int = 5,
               classification: str = None, keyword: str = None, title: str = None):
        """
        Search the patents.
          q               the query text
          mode            bm25 (keyword) or semantic (meaning based)
          k               how many results
          classification  keep only codes starting with this, for example B60B
          keyword         require this word in title or abstract (bm25 mode)
          title           exact title match (bm25 mode)
        """
        results = run_search(q, mode=mode, k=k,
                             classification=classification, keyword=keyword, title=title)
        return {"query": q, "mode": mode, "count": len(results), "results": results}

except ImportError:
    # FastAPI is not installed. The core run_search function still works, which
    # is what the offline test uses. Install fastapi and uvicorn to serve it.
    app = None
