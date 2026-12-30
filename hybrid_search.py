"""Optional offline latent-semantic topic discovery; never an evidence verifier."""
import argparse
import json
import math

from federated_search import FederatedSearch
from build_federated_index import normalize

# Fixed development settings, not calibrated relevance probabilities.
DIMENSIONS = 96
MIN_COSINE = .55
RRF_K = 20
POOL = 50


class HybridSearch:
    """Fit TF-IDF/SVD only on the already validated pinned topic metadata.

    No model downloads, remote embedding API, topic body access or persisted
    vector cache. The lexical engine remains the default everywhere else.
    """
    def __init__(self, lexical=None):
        import numpy as np
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import normalize as unit_normalize
        from threadpoolctl import threadpool_limits

        self.lexical = lexical if lexical is not None else FederatedSearch()
        self.topics = self.lexical.topics
        self.vectorizer = TfidfVectorizer(analyzer=str.split, sublinear_tf=True)
        self.svd = None
        self.vectors = None
        if not self.topics:
            return
        documents = [" ".join(sorted(t.title)*3 + sorted(t.tags)*2 + sorted(t.terms))
                     for t in self.topics]
        if not any(documents):
            return
        matrix = self.vectorizer.fit_transform(documents)
        dimensions = min(DIMENSIONS, matrix.shape[0]-1, matrix.shape[1]-1)
        if dimensions < 2:
            return
        self.svd = TruncatedSVD(n_components=dimensions, random_state=42, n_iter=7)
        with threadpool_limits(limits=1):
            self.vectors = unit_normalize(self.svd.fit_transform(matrix))
        self.vectors = np.asarray(self.vectors)
        self.by_key = {(t.repo,t.row["path"]): i for i,t in enumerate(self.topics)}

    @staticmethod
    def _fallback(rows, limit):
        return [dict(h, lexical_score=h["score"], score=round(1/(RRF_K+rank),8),
                     semantic_cosine=None, retrieval="lexical-fallback")
                for rank,h in enumerate(rows[:limit],1)]

    def search(self, query, limit=10, repository=None):
        if limit < 1:
            return []
        # Fixed candidate depth, independent of requested display limit.
        all_hits = self.lexical.search(query, limit=len(self.topics), repository=repository)
        lexical = all_hits[:POOL]
        if self.svd is None:
            return self._fallback(lexical, limit)
        terms = sorted(set(normalize(query)))
        if len(terms) < 2:
            return self._fallback(lexical, limit)
        known = set(terms) & self.vectorizer.vocabulary_.keys()
        if len(known) < 2 or len(known)/len(terms) < .5:
            return self._fallback(lexical, limit)

        from sklearn.preprocessing import normalize as unit_normalize
        q = unit_normalize(self.svd.transform(self.vectorizer.transform([" ".join(terms)])))[0]
        scores = self.vectors @ q
        # Latent similarity alone is not sufficient: require a literal
        # title/tag anchor and at least two known terms in the source index.
        # This intentionally misses purely zero-overlap paraphrases.
        eligible = []
        words = set(terms)
        for i,t in enumerate(self.topics):
            if repository is not None and t.repo != repository:
                continue
            cosine = float(scores[i])
            if (math.isfinite(cosine) and cosine >= MIN_COSINE
                and words & (t.title | t.tags)
                and len(words & (t.title | t.tags | t.terms)) >= 2):
                eligible.append((i, cosine))
        eligible.sort(key=lambda item: (-round(item[1],8), self.topics[item[0]].repo,
                                         self.topics[item[0]].row["path"]))
        dense_ranks = {i:(rank,cosine) for rank,(i,cosine) in enumerate(eligible[:POOL],1)}
        lexical_ranks = {self.by_key[(h["repository"],h["path"])]: (rank,h)
                         for rank,h in enumerate(lexical,1)}
        # Every eligible semantic candidate passes the lexical engine gate;
        # fetch their provenance via the same engine, not a second URL builder.
        # Do not introduce semantic-only hits when lexical found none.
        if not lexical:
            return []
        refs = {self.by_key[(h["repository"],h["path"])]: h for h in all_hits}
        results = []
        for i in lexical_ranks.keys() | dense_ranks.keys():
            if i not in refs:
                continue
            lex = lexical_ranks.get(i)
            dense = dense_ranks.get(i)
            score = (1/(RRF_K+lex[0]) if lex else 0) + (.65/(RRF_K+dense[0]) if dense else 0)
            row = dict(refs[i])
            row.update(lexical_score=row["score"], score=round(score,8),
                       semantic_cosine=round(dense[1],6) if dense else None,
                       retrieval="lexical+latent-semantic-rrf")
            results.append(row)
        return sorted(results,key=lambda h:(-h["score"],h["repository"],h["path"]))[:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--limit",type=int,default=10)
    parser.add_argument("--repository")
    args = parser.parse_args()
    if not 1 <= args.limit <= POOL:
        parser.error(f"limit must be between 1 and {POOL}")
    try:
        search = HybridSearch()
    except ImportError:
        parser.error("install optional requirements-hybrid.txt first")
    rows = search.search(args.query,args.limit,args.repository)
    print(json.dumps(rows,ensure_ascii=False,indent=2))
    return 0 if rows else 1


if __name__ == "__main__":
    raise SystemExit(main())
