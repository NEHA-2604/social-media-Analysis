from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple
from urllib.parse import urlparse


_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "by",
    "for",
    "if",
    "in",
    "into",
    "is",
    "it",
    "no",
    "not",
    "of",
    "on",
    "or",
    "such",
    "that",
    "the",
    "their",
    "then",
    "there",
    "these",
    "they",
    "this",
    "to",
    "was",
    "will",
    "with",
    "you",
    "your",
    "i",
    "we",
    "our",
    "from",
    "so",
    "out",
    "up",
    "about",
    "just",
    "more",
    "very",
    "can",
    "could",
    "should",
    "would",
    "what",
    "when",
    "where",
    "who",
    "why",
    "how",
    "also",
}


_POSITIVE_WORDS = {
    "love",
    "great",
    "amazing",
    "awesome",
    "nice",
    "good",
    "fantastic",
    "perfect",
    "cool",
    "best",
    "beautiful",
    "wonderful",
    "liked",
    "like",
    "incredible",
    "brilliant",
    "thanks",
    "thank",
    "helpful",
    "fun",
    "beautiful",
    "excellent",
}

_NEGATIVE_WORDS = {
    "hate",
    "worst",
    "terrible",
    "awful",
    "bad",
    "boring",
    "annoying",
    "dislike",
    "disappointed",
    "waste",
    "wasted",
    "garbage",
    "fake",
    "scam",
    "angry",
    "slow",
    "confusing",
    "wrong",
    "poor",
    "issue",
    "issues",
}


def validate_url(url: str) -> Tuple[bool, str]:
    url = (url or "").strip()
    if not url:
        return False, "Please paste a URL."
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "Invalid URL format."
    if parsed.scheme not in ("http", "https"):
        return False, "URL must start with http:// or https://."
    if not parsed.netloc:
        return False, "URL looks incomplete (missing domain)."
    return True, url


def load_env_file(dotenv_path: str | Path) -> Tuple[bool, str]:
    """
    Minimal .env loader that works reliably on Windows Notepad encodings.
    - Supports UTF-8 (with/without BOM) and UTF-16.
    - Loads KEY=VALUE pairs into os.environ if not already set.
    """
    path = Path(dotenv_path)
    if not path.exists():
        return False, f".env not found at {path}"

    raw = None
    last_err: Exception | None = None
    for enc in ("utf-8-sig", "utf-16", "utf-8", "latin-1"):
        try:
            raw = path.read_text(encoding=enc)
            last_err = None
            break
        except Exception as e:
            last_err = e
            continue

    if raw is None:
        return False, f"Failed to read .env ({last_err})"

    loaded = 0
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if not key:
            continue
        existing = os.environ.get(key)
        # Overwrite only when missing or empty. This fixes a common Windows/Streamlit
        # case where variables exist but are blank in the parent environment.
        if existing is None or str(existing).strip() == "":
            os.environ[key] = val
            loaded += 1

    return True, f".env loaded from {path} (set {loaded} values)"


def _stable_seed(text: str) -> int:
    # Stable across sessions so the demo data feels consistent.
    h = hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()
    return int(h[:8], 16)


def tokenize_words(text: str) -> List[str]:
    # Basic tokenization: keep letters/numbers, drop punctuation.
    words = re.findall(r"[A-Za-z0-9']+", text.lower())
    return [w for w in words if w and w not in _STOPWORDS and len(w) > 2]


def extract_keywords(texts: Iterable[str], top_n: int = 10) -> List[Tuple[str, int]]:
    counter: Dict[str, int] = {}
    for t in texts:
        for w in tokenize_words(t or ""):
            counter[w] = counter.get(w, 0) + 1
    # Sort by frequency then alphabetically for stable output.
    items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return items[:top_n]


def sentiment_score(comment: str) -> int:
    tokens = tokenize_words(comment)
    pos = sum(1 for t in tokens if t in _POSITIVE_WORDS)
    neg = sum(1 for t in tokens if t in _NEGATIVE_WORDS)
    return pos - neg


def sentiment_distribution(comments: Iterable[str]) -> Dict[str, int]:
    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for c in comments:
        score = sentiment_score(c or "")
        if score > 0:
            counts["positive"] += 1
        elif score < 0:
            counts["negative"] += 1
        else:
            counts["neutral"] += 1
    return counts


def engagement_rate(views: int, likes: int, comments: int, shares: int = 0) -> float:
    # Return engagement rate in percent.
    views = max(0, int(views or 0))
    likes = max(0, int(likes or 0))
    comments = max(0, int(comments or 0))
    shares = max(0, int(shares or 0))
    if views == 0:
        return 0.0
    return ((likes + comments + shares) / views) * 100.0


def engagement_score(views: int, likes: int, comments: int, shares: int, sentiment: Dict[str, int]) -> float:
    # Simple, explainable scoring:
    # - base score from engagement rate (%)
    # - small bump from comment sentiment positivity ratio
    er = engagement_rate(views, likes, comments, shares)  # percent
    pos = sentiment.get("positive", 0)
    neg = sentiment.get("negative", 0)
    total = max(1, pos + neg + sentiment.get("neutral", 0))
    positivity = pos / total
    # Map engagement rate into 0..100 range, saturating after ~10%.
    base = min(100.0, er * 8.0)
    adjusted = base * (0.75 + 0.5 * positivity)  # 0.75..1.25 multiplier
    return round(min(100.0, adjusted), 2)

