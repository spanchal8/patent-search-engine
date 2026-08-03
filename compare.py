"""
Side by side comparison of the two search engines.

Give it a query and it prints the top results from BM25 (keyword) next to the
top results from semantic search, so you can see the difference directly. The
built in default queries are paraphrases chosen to show where semantic search
finds the right patent and keyword search does not.

Examples:
  python compare.py "a tire that runs without any air"
  python compare.py "attaching a trailer to a truck"
  python compare.py                     runs a set of demo queries
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))

from loader import load_patents
from search import SearchEngine
from semantic import SemanticSearchEngine

DEMO_QUERIES = [
    "a tire that runs without any air",
    "reducing road noise inside the cabin",
    "attaching a trailer to a truck",
]

TOP_K = 3


def print_side(title, results):
    print(f"  {title}")
    if not results:
        print("    (no results)")
        return
    for rank, r in enumerate(results, start=1):
        print(f"    {rank}. {r['title'][:60]}  [{r['classification']}]  score={r['score']}")


def run_query(bm25, semantic, query):
    print("\n" + "=" * 70)
    print(f"QUERY: {query!r}")
    print("=" * 70)
    print_side("BM25 keyword", bm25.search(query, top_k=TOP_K))
    print()
    print_side("Semantic", semantic.search(query, top_k=TOP_K))


def main():
    data_dir = os.path.join(HERE, "data")
    patents = load_patents(data_dir)

    print("Building engines...")
    bm25 = SearchEngine(patents)
    cache = os.path.join(HERE, "embeddings_cache.npy")
    semantic = SemanticSearchEngine(patents, cache_path=cache)

    if len(sys.argv) > 1:
        run_query(bm25, semantic, " ".join(sys.argv[1:]))
    else:
        for q in DEMO_QUERIES:
            run_query(bm25, semantic, q)


if __name__ == "__main__":
    main()
