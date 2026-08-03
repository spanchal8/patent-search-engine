"""
Times search with the hybrid filters off and on.

Because the dataset is tiny, a single search finishes in a fraction of a
millisecond, so we repeat each search many times and report the average. The
raw numbers here are small. The point of this script is to show the shape of
the result and to back up the commentary in the README about why filtering
first is what makes this design scale.
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))

from loader import load_patents
from search import SearchEngine

RUNS = 2000


def time_search(engine, **kwargs):
    """Run the same search many times and return the average time in milliseconds."""
    start = time.perf_counter()
    for _ in range(RUNS):
        engine.search(**kwargs)
    elapsed = time.perf_counter() - start
    return (elapsed / RUNS) * 1000


def main():
    data_dir = os.path.join(HERE, "data")
    patents = load_patents(data_dir)
    engine = SearchEngine(patents)

    query = "tire noise reduction"

    # How many patents each version actually scores.
    all_candidates = len(patents)
    filtered_candidates = len(engine._candidate_indices(classification="B60C"))

    plain_ms = time_search(engine, query=query, top_k=5)
    filtered_ms = time_search(engine, query=query, top_k=5, classification="B60C")

    print("\nBenchmark, average over", RUNS, "runs")
    print("-" * 45)
    print(f"Query: {query!r}")
    print()
    print(f"Without filters: scores {all_candidates} patents, {plain_ms:.4f} ms per search")
    print(f"With B60C filter: scores {filtered_candidates} patents, {filtered_ms:.4f} ms per search")
    print()
    print("Honest takeaway:")
    print("At this size the filtered search is actually a little slower, not")
    print("faster. The reason is that our filter does a linear scan over every")
    print("patent to decide who passes, and that overhead costs more than the")
    print("scoring it saves when there are only 70 patents.")
    print()
    print("Why this flips at scale:")
    print("The fix is to precompute the filters as an index, for example a")
    print("lookup table from classification prefix to patent ids, and keyword")
    print("postings for the title and abstract. Then filtering becomes a fast")
    print("lookup that returns a small candidate set, and the expensive scoring")
    print("only ever runs on that small set. On millions of patents that is the")
    print("difference between scoring everything and scoring a few thousand.")


if __name__ == "__main__":
    main()
