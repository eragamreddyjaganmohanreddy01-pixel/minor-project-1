"""Deterministic (non-ML) feature extraction for email text.

Phase 1 scaffold. This module mirrors the URL extractor contract
(``ml.features.extractor``): a fixed, named feature list plus a pure
string -> dict function. It performs NO machine learning and NO model
inference; the trained email classifier (Phase 2) consumes these features.

Everything here is real and testable now.
"""

from __future__ import annotations

from typing import Iterable

# Keywords that recur in phishing / urgency / luring text. Static analysis
# only -- these are simple substring markers, not a trained signal.
_SUSPICIOUS_WORDS = frozenset(
    {
        "account",
        "action required",
        "attachment",
        "click",
        "credentials",
        "expired",
        "free",
        "gift",
        "immediately",
        "invoice",
        "link",
        "login",
        "password",
        "prize",
        "suspended",
        "unusual activity",
        "urgent",
        "verify",
        "winner",
        "won",
    }
)

_MONEY_WORDS = frozenset(
    {
        "cash",
        "gift card",
        "money",
        "pay",
        "payment",
        "paypal",
        "prize",
        "refund",
        "reward",
        "transfer",
        "wallet",
        "wire",
    }
)

# Ordered tuple defines the canonical feature schema (name -> index).
EMAIL_FEATURE_NAMES: tuple[str, ...] = (
    "subject_length",
    "sender_length",
    "body_length",
    "body_word_count",
    "num_urls",
    "num_unique_urls",
    "num_exclamations",
    "num_question_marks",
    "num_all_caps_words",
    "num_money_terms",
    "num_suspicious_words",
    "num_numeric_sequences",
    "has_attachment_marker",
)

SUSPICIOUS_WORDS = _SUSPICIOUS_WORDS
MONEY_WORDS = _MONEY_WORDS


def _count_words(text: str) -> int:
    return len(text.split())


def _count_all_caps_words(text: str) -> int:
    """Count words (>= 3 letters) fully in uppercase."""
    count = 0
    for word in text.split():
        if len(word) >= 3 and word.isupper():
            count += 1
    return count


def _count_money_terms(text: str) -> int:
    lower = text.lower()
    return sum(lower.count(term) for term in _MONEY_WORDS)


def _count_suspicious_words(text: str) -> int:
    lower = text.lower()
    return sum(lower.count(term) for term in _SUSPICIOUS_WORDS)


def _count_numeric_sequences(text: str) -> int:
    """Count runs of digits length >= 4 (telephone / account-like numbers)."""
    count = 0
    run = 0
    for ch in text:
        if ch.isdigit():
            run += 1
        else:
            if run >= 4:
                count += 1
            run = 0
    if run >= 4:
        count += 1
    return count


def extract_email_features(
    subject: str,
    sender: str,
    body: str,
    urls: Iterable[str] = (),
) -> dict[str, float]:
    """Extract deterministic text features from an email.

    ``urls`` is the list of URL *strings* already found in the email. Only
    their count is used here; they are never visited or fetched.

    Returns a dict keyed by ``EMAIL_FEATURE_NAMES`` with float values.
    """
    subject = subject or ""
    sender = sender or ""
    body = body or ""
    url_list = list(urls) if urls else []

    subject_lower = subject.lower()
    body_lower = body.lower()
    combined = subject + "\n" + body

    return {
        "subject_length": float(len(subject)),
        "sender_length": float(len(sender)),
        "body_length": float(len(body)),
        "body_word_count": float(_count_words(body)),
        "num_urls": float(len(url_list)),
        "num_unique_urls": float(len(set(url_list))),
        "num_exclamations": float(combined.count("!")),
        "num_question_marks": float(combined.count("?")),
        "num_all_caps_words": float(_count_all_caps_words(combined)),
        "num_money_terms": float(_count_money_terms(combined)),
        "num_suspicious_words": float(_count_suspicious_words(combined)),
        "num_numeric_sequences": float(_count_numeric_sequences(combined)),
        "has_attachment_marker": float(
            1.0 if any(
                marker in subject_lower or marker in body_lower
                for marker in ("attachment", "attached", "attached file")
            ) else 0.0
        ),
    }
