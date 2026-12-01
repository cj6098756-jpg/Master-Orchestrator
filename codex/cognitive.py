"""Deterministic local lexical retrieval; no external providers."""
import math
import re
from collections import Counter

def tokens(text):
    return re.findall(r"\w+", text.casefold())

def rank(rows, query, limit=5):
    """Rank only pre-authorized rows. Combine word cosine and phrase matching."""
    q = Counter(tokens(query))
    def score(row):
        title = row["title"]
        content = row["content"]
        d = Counter(tokens(title) * 2 + tokens(content))
        denom = math.sqrt(sum(x*x for x in q.values()) * sum(x*x for x in d.values()))
        cosine = sum(v*d[k] for k,v in q.items()) / denom if denom else 0
        phrase = " ".join(tokens(query))
        match = bool(phrase and phrase in " ".join(tokens(title + " " + content)))
        return cosine + 0.15 * match
    return sorted(rows, key=lambda r: (-score(r), r["id"]))[:limit]
