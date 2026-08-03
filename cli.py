"""
Command line interface for the patent search engine.

Examples:
  python cli.py "tire noise reduction"
  python cli.py "wheel spoke" --classification B60B
  python cli.py "belt ply" --keyword pneumatic --top 3
  python cli.py "" --title "SPOKE"
"""

import argparse
import os
import sys

# Make the src folder importable no matter where you run this from.
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "src"))

from loader import load_patents
from search import SearchEngine


def main():
    parser = argparse.ArgumentParser(description="Search vehicle patent applications.")
    parser.add_argument("query", help="Words to search for. Use empty quotes if you only want filters.")
    parser.add_argument("--classification", help="Keep only patents whose code starts with this, for example B60B.")
    parser.add_argument("--keyword", help="Keep only patents with this word in the title or abstract.")
    parser.add_argument("--title", help="Find the patent with exactly this title.")
    parser.add_argument("--top", type=int, default=5, help="How many results to show. Default is 5.")
    args = parser.parse_args()

    data_dir = os.path.join(HERE, "data")
    patents = load_patents(data_dir)
    engine = SearchEngine(patents)

    results = engine.search(
        query=args.query,
        top_k=args.top,
        classification=args.classification,
        keyword=args.keyword,
        title=args.title,
    )

    if not results:
        print("\nNo patents matched.")
        return

    print(f"\nTop {len(results)} results:\n")
    for rank, r in enumerate(results, start=1):
        print(f"{rank}. {r['title']}  [{r['classification']}]  score={r['score']}")
        print(f"   Document number: {r['doc_number']}")
        snippet = r["snippet"]
        if len(snippet) > 220:
            snippet = snippet[:220] + "..."
        print(f"   Why it matched: {snippet}")
        print()


if __name__ == "__main__":
    main()
