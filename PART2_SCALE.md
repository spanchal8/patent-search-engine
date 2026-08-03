# Part 2: Running This Search at Scale

The engine in this repo searches 70 patents in memory. The real patent database
is on the order of 10 million documents and grows every week. This document
describes a system that runs the same search at that scale, the pipelines that
feed it, a rough cost estimate, how errors and status are handled, and the main
challenges. It is meant to be concrete enough that an intern could start
building from it.

## Goal

Given a query, return the most relevant patents from a collection of about 10
million, supporting both keyword search and semantic search, plus the hybrid
filters on classification, title, and abstract from Part 1. Target a query
response under about 300 ms and support new filings being added continuously.

## Two ideas that carry over from Parts 1 and 3

1. Keyword search and semantic search are separate indexes. Keyword search is a
   classic inverted index. Semantic search is a vector index. The system keeps
   both, because they answer different kinds of questions, and the Part 3 eval
   showed semantic recovering queries that keyword search misses entirely.
2. Filters run first, scoring runs second. This is the efficiency point from the
   Part 1 benchmark. At scale the filters are backed by indexes, not linear
   scans, so they cheaply cut the candidate set before the expensive ranking.

## System components

- **Object storage** (for example S3). The raw patent JSON, the source of truth.
- **Ingestion service**. Reads new filings, validates them, cleans the text, and
  writes normalized records. This is the loader from Part 1, scaled up.
- **Job queue** (for example Redis or SQS). Ingestion enqueues one job per batch
  of patents. Workers pull jobs to generate embeddings and update indexes. A
  queue decouples the slow embedding work from ingestion and lets the system
  scale by adding workers.
- **Embedding workers** (GPU). Pull batches from the queue, run the
  sentence-transformers model, and write vectors to the vector index. Batched on
  GPU for throughput.
- **Vector index** (for example FAISS behind a service, pgvector, or a managed
  vector database). Stores the roughly 15 GB of embeddings and answers nearest
  neighbor queries. Uses an approximate index such as HNSW so search stays fast
  at 10 million vectors.
- **Keyword index** (for example OpenSearch or Elasticsearch). Holds the
  inverted index for BM25 and also serves the hybrid filters, since
  classification prefix, title, and abstract keyword lookups are exactly what a
  search index is good at.
- **Query API** (FastAPI). The service in `app.py` is a small version of this.
  It takes a query, applies filters through the keyword index, runs keyword or
  vector ranking, optionally re-ranks, and returns results.
- **Metadata store** (Postgres). Tracks each patent, which indexes it is in, and
  the status of every ingestion and embedding job.

## Major pipelines

### Ingestion (continuous)
New filings land in object storage. The ingestion service validates each record
against the required fields (title, abstract, claims), cleans the claim text,
and writes a normalized record. Records missing required fields are routed to a
dead letter location for review rather than dropped silently. Each accepted
batch becomes a job on the queue.

### Embedding and indexing (async, from the queue)
Embedding workers pull batches, generate vectors on GPU, and upsert them into the
vector index. In parallel the normalized text is written to the keyword index.
Both writes are idempotent and keyed by document number, so a retried job cannot
create duplicates. When both indexes confirm the write, the metadata store marks
the patent as searchable.

### Query (synchronous, user facing)
A request hits the query API. Filters are resolved against the keyword index
first to get a candidate set. Then the chosen ranker runs: BM25 through the
keyword index, or nearest neighbor through the vector index. Results are merged
with metadata and returned. An optional re-rank step could refine the top
candidates, which is a natural follow on enhancement.

## Rough cost estimate

These are order of magnitude figures to show the shape of the cost, not a quote.

- **One time embedding of 10 million patents.** A small GPU can embed on the
  order of a couple thousand patents per second, so the full corpus is a few
  hours of GPU time, which is on the order of tens of dollars.
- **Vector storage.** 10 million vectors at 384 dimensions and 4 bytes each is
  about 15 GB, which needs to sit in memory for fast search. That points to an
  instance with roughly 32 to 64 GB of RAM, on the order of a few hundred dollars
  per month, or a managed vector database at a comparable range.
- **Keyword index.** A small OpenSearch cluster, on the order of a few hundred
  dollars per month.
- **Query API.** A couple of small instances behind a load balancer, on the order
  of one hundred dollars per month.
- **Object and metadata storage.** Cheap, on the order of tens of dollars per
  month.

Steady state lands roughly in the high hundreds to about one thousand dollars per
month, with a small one time embedding cost. The largest lever is the vector
index memory, so an approximate index and quantization matter for cost, not just
speed.

## Error handling

- **Validation failures** go to a dead letter store with the reason, so bad
  records are visible and fixable instead of lost.
- **Transient failures** (a worker dies mid batch, the model service times out)
  are retried with backoff. Because writes are idempotent and keyed by document
  number, retries are safe.
- **Poison jobs** that fail repeatedly are moved off the main queue after a few
  attempts so they do not block healthy work.

## Tracking contents and status

The metadata store is the single place to answer "what is in the system and what
state is it in." Each patent has a status such as ingested, embedded, indexed, or
failed. From that you get simple dashboards: how many patents are searchable, the
queue backlog, embedding throughput, and error rates. Query latency and result
counts are logged from the API for monitoring.

## Main challenges at scale

- **Vector index memory and speed.** Exact nearest neighbor over 10 million
  vectors is too slow, so an approximate index such as HNSW is required, which
  trades a little recall for a large speed gain. Memory is the real cost driver.
- **Re-embedding on model change.** Improving the embedding model means
  re-embedding the whole corpus, which is expensive and must be done without
  taking search down. This is handled by building the new index alongside the old
  one and switching over once it is ready.
- **Keeping the two indexes consistent.** A patent should not be searchable by
  keyword but missing from the vector index. The metadata store gates a patent as
  searchable only after both writes confirm.
- **Hybrid search efficiency.** As noted in Part 1, filters must be index backed
  so they shrink the candidate set cheaply, otherwise the filter step becomes the
  bottleneck.

## The proof of concept in this repo

`app.py` is a tiny version of the query API layer described above. It wraps the
Part 1 and Part 3 engines in a FastAPI service with a `/search` endpoint that
supports both modes and the hybrid filters, plus a `/health` endpoint. It builds
the keyword engine at startup and the semantic engine lazily on first use, which
mirrors how the real system would avoid paying the model cost until it is needed.

Run it:
```
pip install fastapi uvicorn
uvicorn app:app --reload
```
Then open http://127.0.0.1:8000/docs and try a search, for example
`/search?q=airless+tire&mode=semantic`.
