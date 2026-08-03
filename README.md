# Patent Search Engine

A search engine over vehicle patent applications. You give it a query, it
returns the most relevant patents ranked, and each result shows the claim or
snippet that matched so you can see why. On top of ranking it supports hybrid
filters that a patent examiner actually needs.

## Problem statement

Patent work is a search problem. Before filing, an inventor has to find earlier
patents that might already cover their idea. Before selling a product, a company
has to check that nobody else's claims cover what they are doing. Both come down
to one thing: given an idea, find the most relevant patents in a large pile.

This project builds that search over a set of vehicle patent applications and
adds the filtered, precise search that examiners rely on in practice.

## What it does (Part 1)

1. Ranks patents against a text query using BM25, a standard keyword scoring
   method that rewards rare informative words and does not let long documents
   win just because they are long.
2. Supports three hybrid filters:
   - classification code prefix, for example B60B for vehicle wheels
   - a keyword that must appear in the title or abstract
   - an exact title match
3. Shows the best matching claim for each result so the match is explainable.
4. Includes a benchmark that times search with the filters off and on, with
   commentary on how to make filtering fast at large scale.

## Data decision

Each patent is indexed on its title, abstract, and claims, because those carry
the strongest signal about what the invention is. A record is kept only if it
has all three of those fields. In this dataset every one of the 70 records is
complete, so nothing is dropped, but the rule keeps the loader safe on messier
data. Claim text is cleaned to remove the leading claim number, for example the
"2 ." in front of a dependent claim.

## Project layout

```
thinkstruct-patent-search/
  data/              the patent json files
  src/
    loader.py        reads and cleans the records
    search.py        BM25 engine and the hybrid filters (Part 1)
    semantic.py      embedding search engine (Part 3)
    eval_data.py     labeled queries for evaluation (Part 3)
  cli.py             run keyword searches from the terminal (Part 1)
  benchmark.py       timing with and without filters (Part 1)
  compare.py         BM25 vs semantic side by side (Part 3)
  eval.py            hit rate and MRR for both engines (Part 3)
  app.py             FastAPI query service, proof of concept (Part 2)
  PART2_SCALE.md     the scale design document (Part 2)
  requirements.txt
  README.md
```

## How to run

There is nothing to install. You need Python 3.8 or newer.

From inside the `thinkstruct-patent-search` folder:

Plain search:
```
python cli.py "tire noise reduction"
```

Filter by classification, for example wheels only:
```
python cli.py "wheel spoke" --classification B60B
```

Require a keyword in the title or abstract:
```
python cli.py "belt ply" --keyword pneumatic --top 3
```

Find a patent by exact title (leave the query empty):
```
python cli.py "" --title "SPOKE"
```

Run the timing benchmark:
```
python benchmark.py
```

## Part 3 enhancement: semantic search

BM25 matches words. It cannot connect "a tire that runs without any air" to a
patent titled "NON-PNEUMATIC TIRE" because they share no words. Semantic search
fixes this by comparing meaning. Each patent and the query are turned into an
embedding, and results are ranked by cosine similarity.

Why this enhancement: retrieval is the core of patent search, and the real gap
in a keyword baseline is exactly these paraphrase cases. This is also where I do
my strongest work, so it is an honest fit rather than a bolt on.

What is included:
- `src/semantic.py`, the embedding search engine using sentence-transformers
  with the small, fast all-MiniLM-L6-v2 model. Document embeddings are computed
  once and cached to disk, so repeat runs skip the work.
- `compare.py`, a side by side view of BM25 and semantic results for the same
  query, so the difference is visible at a glance.
- `eval.py` with `src/eval_data.py`, a labeled evaluation harness. It runs a set
  of paraphrase queries with known correct answers through both engines and
  reports hit rate and MRR, so the improvement is a number, not an opinion.

Measured results on the six labeled queries:

| Engine        | Hit rate @5 | MRR @5 |
|---------------|-------------|--------|
| BM25 keyword  | 0.67        | 0.583  |
| Semantic      | 1.00        | 0.917  |

Keyword search misses a third of these queries. Semantic search finds the right
patent in all six and ranks them much higher. The two queries BM25 misses are
the clearest paraphrase cases: "a tire that runs without any air" (which semantic
maps to AIRLESS TIRE and NON-PNEUMATIC TIRE) and "reducing road noise inside the
cabin" (which semantic maps to DISCRETE SOUND ABSORBERS FOR TIRE CAVITY NOISE
REDUCTION), neither of which shares words with its target patent.

### How to run Part 3

Install the two dependencies first:
```
pip install sentence-transformers numpy
```
The first run downloads the model, about 90 MB, one time.

Side by side comparison on the demo queries:
```
python compare.py
```
Or a single query of your own:
```
python compare.py "a tire that runs without any air"
```
Run the evaluation harness to see the numbers for both engines:
```
python eval.py
```

## Part 2: implementation at scale

`PART2_SCALE.md` describes how this search would run over 10 million patents
instead of 70: the system components, the ingestion and embedding pipelines, a
rough cost estimate, error handling, status tracking, and the main challenges.

The proof of concept for Part 2 is `app.py`, a small FastAPI service that wraps
the search engines behind a REST endpoint. It is one component of the larger
design, the query service layer.

Run it:
```
pip install fastapi uvicorn
uvicorn app:app --reload
```
Then open http://127.0.0.1:8000/docs for an interactive page, or try
http://127.0.0.1:8000/search?q=airless+tire&mode=semantic

## On the benchmark and scale

At 70 patents the filtered search is actually slightly slower than the plain
search, not faster. The filter does a linear scan over every patent to decide
who passes, and that overhead costs more than the scoring it saves at this size.

The way this flips at real scale is to precompute the filters as an index: a
lookup table from classification prefix to patent ids, and keyword postings for
the title and abstract. Filtering then becomes a fast lookup that returns a small
candidate set, and the expensive scoring only ever runs on that small set. On
millions of patents that is the difference between scoring everything and scoring
a few thousand. This is the same idea as a database using an index to narrow rows
before a full scan.

## On the use of AI tools

I used Claude as a pair programmer while building this. The design decisions,
the choice to keep Part 1 a keyword baseline, the pure Python BM25 so the project
runs with no dependencies, and the honest reading of the benchmark, are mine.
