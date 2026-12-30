"""Pure-Python ranking baseline. Scores are local to a trace's eligible set."""
import math
import re
from collections import Counter
from typing import Callable

Ranker = Callable[[str, list[dict]], dict[str, float]]


def _terms(text):
    return re.findall(r"[^\W_]+", text.casefold())


def bm25(query: str, documents: list[dict]) -> dict[str, float]:
    """Return scores for documents with lexical matches. k1=1.5, b=0.75."""
    if not documents:
        return {}
    terms = set(_terms(query))
    lengths = {}
    counts = {}
    frequency = Counter()
    for doc in documents:
        tokens = _terms(doc["text"])
        key = doc["id"]
        lengths[key] = len(tokens)
        counts[key] = Counter(t for t in tokens if t in terms)
        frequency.update(counts[key].keys())
    size = len(documents)
    mean = sum(lengths.values()) / size or 1.0
    idf = {
        term: math.log(1 + (size - n + 0.5) / (n + 0.5))
        for term, n in frequency.items()
    }
    return {
        key: sum(
            idf[term] * count * 2.5 / (count + 1.5 * (0.25 + 0.75 * lengths[key] / mean))
            for term, count in hits.items()
        )
        for key, hits in counts.items() if hits
    }
