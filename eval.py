"""
Evaluation harness.

Runs the labeled queries through both engines and reports two standard
retrieval metrics:

  Hit rate at k   the share of queries where a correct patent shows up in the
                  top k results. Answers "did we find it at all".

  MRR at k        mean reciprocal rank. If the first correct patent is at
                  position 1 you score 1.0, at position 2 you score 0.5, at
                  position 3 you score 0.33, and so on. Answers "how high did
                  we rank it". Higher is better for both.

This is the kind of before and after measurement you use to justify a change to
a search system with numbers instead of opinions.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))

from loader import load_patents
from search import SearchEngine
from semantic import SemanticSearchEngine
from eval_data import EVAL_SET

K = 5


def reciprocal_rank(results, relevant):
    """Return 1 over the rank of the first correct result, or 0 if none appear."""
    for position, r in enumerate(results, start=1):
        if r["doc_number"] in relevant:
            return 1.0 / position
    return 0.0


def evaluate(name, search_fn, k=K):
    """Run every query through one engine and average the metrics."""
    hits = 0
    rr_total = 0.0
    for item in EVAL_SET:
        results = search_fn(item["query"], k)
        found = any(r["doc_number"] in item["relevant"] for r in results)
        if found:
            hits += 1
        rr_total += reciprocal_rank(results, item["relevant"])

    n = len(EVAL_SET)
    hit_rate = hits / n
    mrr = rr_total / n
    print(f"{name:<20} hit rate @{k} = {hit_rate:.2f}    MRR @{k} = {mrr:.3f}")
    return hit_rate, mrr


def main():
    data_dir = os.path.join(HERE, "data")
    patents = load_patents(data_dir)

    print("\nBuilding engines...")
    bm25 = SearchEngine(patents)
    cache = os.path.join(HERE, "embeddings_cache.npy")
    semantic = SemanticSearchEngine(patents, cache_path=cache)

    print("\nEvaluation over", len(EVAL_SET), "labeled queries")
    print("-" * 60)
    evaluate("BM25 keyword", lambda q, k: bm25.search(q, top_k=k))
    evaluate("Semantic", lambda q, k: semantic.search(q, top_k=k))
    print("-" * 60)
    print("The queries use different words than the target patents on purpose,")
    print("which is where semantic search is expected to pull ahead of keyword")
    print("matching. The numbers above show the real gap on this data.")


if __name__ == "__main__":
    main()
