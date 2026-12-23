"""Safe lexical URL feature extraction.

This module builds features from the URL *string only*. It never:

- opens a URL
- crawls a website
- downloads or executes content
- sends any network request

It is safe to run on arbitrary, untrusted URL text and is reused by both
model training and the live API.
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Tuple
from urllib.parse import urlparse

# ---------------------------------------------------------------------------
# Static knowledge used by the extractor
# ---------------------------------------------------------------------------

# TLDs that are frequently abused in phishing campaigns.
SUSPICIOUS_TLDS: set = {
    "zip", "ru", "tk", "ml", "ga", "cf", "gq", "top", "xyz", "click",
    "link", "work", "cam", "icu", "info", "buzz", "live", "rest",
}

# Brand names / verbs that are frequently present in credential-harvesting URLs.
SUSPICIOUS_KEYWORDS: List[str] = [
    "login", "signin", "sign-in", "verify", "verification", "secure",
    "account", "update", "confirm", "password", "credential", "webscr",
    "bank", "banking", "paypal", "amazon", "apple", "netflix", "microsoft",
    "google", "facebook", "instagram", "whatsapp", "wallet", "bitcoin",
    "crypto", "bonus", "free", "winner", "prize", "alert", "unusual",
    "suspended", "billing", "invoice", "authentication", "authenticate",
    "security", "recovery", "restore", "unlock", "2fa", "otp",
]

# Patterns used for counting.
_DOT_RE = re.compile(r"\.", re.IGNORECASE)
_DIGIT_RE = re.compile(r"\d")
_LETTER_RE = re.compile(r"[a-zA-Z]")
_HYPHEN_RE = re.compile(r"-", re.IGNORECASE)
_SPECIAL_RE = re.compile(r"[^a-zA-Z0-9]")
_PERCENT_RE = re.compile(r"%")
_EQUALS_RE = re.compile(r"=")
_QUESTION_RE = re.compile(r"\?")
_WHITESPACE_RE = re.compile(r"\s|%20|%0a|%0d", re.IGNORECASE)
_PUNYCODE_RE = re.compile(r"xn--", re.IGNORECASE)
_AT_RE = re.compile(r"@")
_HTTP_RE = re.compile(r"http", re.IGNORECASE)
_KEYWORD_RE = re.compile(
    "|".join(re.escape(k) for k in SUSPICIOUS_KEYWORDS),
    re.IGNORECASE,
)
_IPV4_RE = re.compile(
    r"(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
)
_IPV6_RE = re.compile(r"\[[0-9a-fA-F:]+\]")

# Feature names in fixed order. Both training and the API use this list.
FEATURE_NAMES: Tuple[str, ...] = (
    "url_length",
    "hostname_length",
    "path_length",
    "query_length",
    "num_dots",
    "num_subdomains",
    "hostname_num_hyphens",
    "hostname_has_multiple_hyphens",
    "num_digits",
    "num_letters",
    "num_special_chars",
    "is_https",
    "has_ip_address",
    "has_at_symbol",
    "has_port",
    "num_query_params",
    "path_depth",
    "tld_length",
    "hostname_has_digits",
    "is_punycode",
    "is_suspicious_tld",
    "has_suspicious_keywords",
    "num_suspicious_keywords",
    "has_http_in_middle",
    "has_whitespace",
    "num_percent_encoding",
    "percent_encoding_ratio",
    "digit_ratio",
    "letter_ratio",
    "hostname_entropy",
    "num_equals_in_query",
    "redirection_count",
)


def _shannon_entropy(text: str) -> float:
    """Shannon entropy of a string (higher = more random-looking)."""
    if not text:
        return 0.0
    length = len(text)
    freq: Dict[str, int] = {}
    for ch in text:
        freq[ch] = freq.get(ch, 0) + 1
    return -sum(
        (count / length) * math.log2(count / length) for count in freq.values()
    )


def _parse(url: str):
    """Parse a URL safely.

    If the URL has no scheme, prepend a fake scheme *for parsing only*.
    This is pure string manipulation -- no network access ever happens.
    """
    cleaned = url.strip()
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", cleaned):
        cleaned = "http://" + cleaned
    return urlparse(cleaned)


def extract_features(url: str) -> Dict[str, float]:
    """Extract a deterministic dictionary of features from a URL string."""
    url = (url or "").strip()
    parsed = _parse(url)

    scheme = parsed.scheme.lower()
    hostname = parsed.hostname or ""
    path = parsed.path or ""
    if path == "/":
        path = ""
    query = parsed.query or ""
    fragment = parsed.fragment or ""

    hostname_labels = [label for label in hostname.split(".") if label]
    num_labels = len(hostname_labels)

    if num_labels <= 2:
        num_subdomains = 0
    else:
        num_subdomains = num_labels - 2

    tld = hostname_labels[-1] if hostname_labels else ""

    port = parsed.port
    has_port = int(port is not None)

    # Number of path segments ('' excluded by split()).
    path_segments = [seg for seg in path.split("/") if seg]
    path_depth = len(path_segments)

    # "http" appearing again after the scheme (double-scheme trick / redirect chains).
    scheme_prefix_len = len(scheme) + 3  # "http://"
    tail = url[scheme_prefix_len:] if len(url) > scheme_prefix_len else ""
    http_occurrences = len(_HTTP_RE.findall(tail))

    query_params = [p for p in query.split("&") if p]

    is_suspicious_tld = int(tld.lower() in SUSPICIOUS_TLDS)
    keywords_matched = set(_KEYWORD_RE.findall(url.lower()))
    num_keywords = len(keywords_matched)

    return {
        "url_length": float(len(url)),
        "hostname_length": float(len(hostname)),
        "path_length": float(len(path)),
        "query_length": float(len(query)),
        "num_dots": float(len(_DOT_RE.findall(url))),
        "num_subdomains": float(num_subdomains),
        "hostname_num_hyphens": float(len(_HYPHEN_RE.findall(hostname))),
        "hostname_has_multiple_hyphens": float(len(_HYPHEN_RE.findall(hostname)) >= 2),
        "num_digits": float(len(_DIGIT_RE.findall(url))),
        "num_letters": float(len(_LETTER_RE.findall(url))),
        "num_special_chars": float(len(_SPECIAL_RE.findall(url))),
        "is_https": float(scheme == "https"),
        "has_ip_address": float(bool(_IPV4_RE.search(hostname) or _IPV6_RE.search(url))),
        "has_at_symbol": float(bool(_AT_RE.search(url))),
        "has_port": float(has_port),
        "num_query_params": float(len(query_params)),
        "path_depth": float(path_depth),
        "tld_length": float(len(tld)),
        "hostname_has_digits": float(bool(_DIGIT_RE.search(hostname))),
        "is_punycode": float(bool(_PUNYCODE_RE.search(hostname))),
        "is_suspicious_tld": float(is_suspicious_tld),
        "has_suspicious_keywords": float(num_keywords > 0),
        "num_suspicious_keywords": float(num_keywords),
        "has_http_in_middle": float(http_occurrences > 0),
        "has_whitespace": float(bool(_WHITESPACE_RE.search(url))),
        "num_percent_encoding": float(len(_PERCENT_RE.findall(url))),
        "percent_encoding_ratio": float(len(_PERCENT_RE.findall(url)) / max(len(url), 1)),
        "digit_ratio": float(len(_DIGIT_RE.findall(url)) / max(len(url), 1)),
        "letter_ratio": float(len(_LETTER_RE.findall(url)) / max(len(url), 1)),
        "hostname_entropy": float(_shannon_entropy(hostname)),
        "num_equals_in_query": float(len(_EQUALS_RE.findall(query))),
        "redirection_count": float(max(http_occurrences - 1, 0)),
    }


def feature_vector(url: str) -> List[float]:
    """Return the feature values as a flat list aligned to FEATURE_NAMES."""
    features = extract_features(url)
    return [features[name] for name in FEATURE_NAMES]


def feature_count() -> int:
    """Number of features produced by the extractor."""
    return len(FEATURE_NAMES)
