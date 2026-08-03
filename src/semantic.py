"""
Semantic search engine.

Where BM25 matches words, this matches meaning. It turns each patent and the
query into an embedding, a vector that captures what the text is about, and
ranks patents by how close their vector is to the query vector using cosine
similarity. This lets a search for "tire that runs without air" find a patent
titled "NON-PNEUMATIC TIRE" even though they share no words.

We embed the title and abstract of each patent. Those two fields describe the
invention in clean natural language, which is what embedding models handle best.
Claims are long, repetitive legalese that the model would truncate anyway, so we
leave them out of the semantic text on purpose.

The model is loaded once. The document embeddings are computed once and can be
cached to disk, so repeated runs are fast because they skip re embedding.
"""

import os
import numpy as np

DEFAULT_MODEL = "all-MiniLM-L6-v2"


class SemanticSearchEngine:
    def __init__(self, patents, model_name=DEFAULT_MODEL, model=None, cache_path=None):
        """
        Build the semantic index.

        patents     the list of patent dicts from the loader
        model_name  which sentence-transformers model to load
        model       an already built model, mainly used for testing so the
                    engine can run without downloading anything
        cache_path  optional path to save and reuse the document embeddings
        """
        self.patents = patents
        self.texts = [self._semantic_text(p) for p in patents]

        # Load the embedding model unless one was handed in.
        if model is None:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(model_name)
        self.model = model

        self.doc_embeddings = self._load_or_build_embeddings(cache_path)

    def _semantic_text(self, patent):
        """The text we embed for each patent: its title and abstract."""
        return f"{patent['title']}. {patent['abstract']}"

    def _load_or_build_embeddings(self, cache_path):
        """
        Reuse cached embeddings when they match the current set of patents,
        otherwise compute them and save for next time.
        """
        if cache_path and os.path.exists(cache_path):
            cached = np.load(cache_path)
            if cached.shape[0] == len(self.patents):
                print(f"Loaded cached embeddings from {cache_path}.")
                return cached.astype(np.float32)

        print("Building embeddings for all patents, one time cost...")
        embeddings = self.model.encode(
            self.texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        embeddings = np.asarray(embeddings, dtype=np.float32)

        if cache_path:
            np.save(cache_path, embeddings)
            print(f"Saved embeddings to {cache_path}.")

        return embeddings

    def search(self, query, top_k=5):
        """
        Embed the query and return the top_k most similar patents.
        Because the vectors are normalized, a plain dot product gives the
        cosine similarity, so this is a single fast matrix multiply.
        """
        query_vec = self.model.encode([query], normalize_embeddings=True)
        query_vec = np.asarray(query_vec, dtype=np.float32)[0]

        similarities = self.doc_embeddings @ query_vec
        top_indices = np.argsort(-similarities)[:top_k]

        results = []
        for i in top_indices:
            patent = self.patents[int(i)]
            snippet = patent["abstract"]
            if len(snippet) > 220:
                snippet = snippet[:220] + "..."
            results.append({
                "score": round(float(similarities[i]), 3),
                "doc_number": patent["doc_number"],
                "title": patent["title"],
                "classification": patent["classification"],
                "snippet": snippet,
            })
        return results
