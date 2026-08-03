"""
The search engine.

It ranks patents against a query using BM25, a well known keyword scoring
method that rewards rare, informative words and does not let very long
documents dominate just because they contain more text.

On top of the ranking it supports three hybrid filters:
  1. classification code prefix, for example B60B for vehicle wheels
  2. a keyword that must appear in the title or abstract
  3. an exact title match

Design choice that matters:
The filters run first and produce a small set of candidate patents. BM25 then
scores only those candidates instead of the whole collection. On this tiny
dataset the effect is invisible, but this is exactly the pattern that lets the
same design scale to millions of patents, because the cheap filters cut the
expensive scoring down to a fraction of the data. This is the same idea as a
database using an index to narrow rows before a full scan.
"""

import math
import re
from collections import Counter

# Split text into lowercase word tokens. Anything that is not a letter or a
# digit is treated as a separator.
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

# BM25 tuning knobs. These are the standard defaults and work well in practice.
K1 = 1.5
B = 0.75


def tokenize(text):
    """Turn a block of text into a list of lowercase word tokens."""
    return TOKEN_PATTERN.findall(text.lower())


class SearchEngine:
    def __init__(self, patents):
        """
        Build the BM25 index once at startup.
        We precompute the token lists, document lengths, the average document
        length, and the inverse document frequency for every term so that each
        later query is fast.
        """
        self.patents = patents
        self.doc_tokens = [tokenize(p["search_text"]) for p in patents]
        self.doc_lengths = [len(tokens) for tokens in self.doc_tokens]

        total_length = sum(self.doc_lengths)
        self.avg_doc_length = total_length / len(patents) if patents else 0.0

        # Term frequency per document, stored as a Counter for quick lookups.
        self.doc_term_counts = [Counter(tokens) for tokens in self.doc_tokens]

        # Document frequency, meaning how many documents each term appears in.
        doc_freq = Counter()
        for counts in self.doc_term_counts:
            for term in counts:
                doc_freq[term] += 1

        # Inverse document frequency. This version stays positive even for very
        # common terms, which keeps scores well behaved.
        num_docs = len(patents)
        self.idf = {}
        for term, freq in doc_freq.items():
            self.idf[term] = math.log(1 + (num_docs - freq + 0.5) / (freq + 0.5))

    def _bm25_score(self, query_tokens, doc_index):
        """Compute the BM25 score of one document for the given query tokens."""
        counts = self.doc_term_counts[doc_index]
        doc_len = self.doc_lengths[doc_index]
        score = 0.0
        for term in query_tokens:
            if term not in counts:
                continue
            freq = counts[term]
            idf = self.idf.get(term, 0.0)
            numerator = freq * (K1 + 1)
            denominator = freq + K1 * (1 - B + B * doc_len / self.avg_doc_length)
            score += idf * numerator / denominator
        return score

    def _candidate_indices(self, classification=None, keyword=None, title=None):
        """
        Apply the hybrid filters and return the indices of patents that pass.
        This runs before scoring so we only score patents that survive.
        """
        indices = range(len(self.patents))
        results = []
        for i in indices:
            patent = self.patents[i]

            if classification:
                if not patent["classification"].upper().startswith(classification.upper()):
                    continue

            if keyword:
                haystack = (patent["title"] + " " + patent["abstract"]).lower()
                if keyword.lower() not in haystack:
                    continue

            if title:
                if patent["title"].strip().lower() != title.strip().lower():
                    continue

            results.append(i)
        return results

    def _best_snippet(self, query_tokens, patent):
        """
        Pick the single claim that overlaps the query the most so the user can
        see why a patent matched. Falls back to the abstract if no claim shares
        any words with the query.
        """
        query_set = set(query_tokens)
        best_claim = None
        best_overlap = 0
        for claim in patent["claims"]:
            overlap = len(query_set & set(tokenize(claim)))
            if overlap > best_overlap:
                best_overlap = overlap
                best_claim = claim
        if best_claim:
            return best_claim
        return patent["abstract"]

    def search(self, query, top_k=5, classification=None, keyword=None, title=None):
        """
        Run a search and return the top ranked patents.

        Each result is a dictionary with the patent, its BM25 score, and the
        best matching snippet. Filters are optional. When given, they shrink the
        candidate set before scoring.
        """
        query_tokens = tokenize(query)
        candidates = self._candidate_indices(classification, keyword, title)

        scored = []
        for i in candidates:
            score = self._bm25_score(query_tokens, i)
            scored.append((score, i))

        # Rank by score, highest first, and keep the top results.
        scored.sort(key=lambda pair: pair[0], reverse=True)

        results = []
        for score, i in scored[:top_k]:
            patent = self.patents[i]
            results.append({
                "score": round(score, 3),
                "doc_number": patent["doc_number"],
                "title": patent["title"],
                "classification": patent["classification"],
                "snippet": self._best_snippet(query_tokens, patent),
            })
        return results
