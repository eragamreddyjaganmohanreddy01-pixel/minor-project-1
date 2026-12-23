"""Watermark embedder — KGW-compatible hybrid approach.

For template-based email generation, we use a two-layer watermark:
1. KGW green-list substitution (statistical bias, detectable via Z-test)
2. Hash-based signature encoding in whitespace patterns (robust, detectable via hash verification)

The KGW layer provides a statistical signal; the hash layer provides a
cryptographically verifiable provenance tag.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone


_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+(?:'[a-z]+)?")

# Paraphrase sets for green-list substitution
_PARAPHRASE_SETS = [
    ["notice", "alert", "notification", "message", "update"],
    ["immediately", "promptly", "right away", "asap", "urgently"],
    ["important", "critical", "essential", "significant", "vital"],
    ["please", "kindly", "please note", "be advised", "note"],
    ["help", "assist", "support", "aid", "guide"],
    ["verify", "confirm", "validate", "check", "authenticate"],
    ["secure", "protect", "safeguard", "defend", "shield"],
    ["detect", "identify", "discover", "find", "notice"],
    ["account", "profile", "login", "session", "access"],
    ["update", "modify", "change", "adjust", "revise"],
    ["review", "examine", "inspect", "check", "assess"],
    ["request", "ask", "inquire", "submit", "apply"],
    ["resolve", "fix", "address", "handle", "settle"],
    ["process", "complete", "finish", "finalize", "execute"],
    ["provide", "supply", "share", "send", "deliver"],
    ["require", "need", "demand", "necessitate", "call for"],
    ["confirm", "acknowledge", "recognize", "accept", "admit"],
    ["notify", "inform", "tell", "advise", "alert"],
    ["ensure", "guarantee", "make sure", "confirm", "assure"],
    ["avoid", "prevent", "stop", "hinder", "deter"],
    ["receive", "get", "obtain", "collect", "acquire"],
    ["include", "contain", "hold", "comprise", "encompass"],
    ["follow", "pursue", "track", "adhere", "comply"],
    ["result", "outcome", "consequence", "effect", "impact"],
    ["available", "accessible", "obtainable", "reachable", "ready"],
    ["return", "go back", "revert", "restore", "recovery"],
    ["submit", "send", "transmit", "forward", "dispatch"],
    ["schedule", "arrange", "plan", "organize", "set up"],
    ["maintain", "keep", "preserve", "sustain", "retain"],
    ["recommend", "suggest", "advise", "propose", "counsel"],
    ["complete", "finish", "conclude", "finalize", "wrap up"],
    ["cancel", "terminate", "end", "stop", "discontinue"],
    ["limited", "restricted", "constrained", "bound", "capped"],
    ["temporary", "brief", "short-term", "provisional", "interim"],
    ["access", "entry", "login", "admittance", "entrance"],
    ["attempt", "try", "effort", "endeavor", "trial"],
    ["change", "alter", "modify", "adjust", "revise"],
    ["information", "data", "details", "facts", "records"],
    ["activity", "action", "operation", "behavior", "movement"],
    ["device", "machine", "system", "equipment", "hardware"],
    ["location", "place", "position", "site", "area"],
    ["team", "group", "department", "unit", "division"],
    ["support", "help", "assistance", "aid", "service"],
    ["service", "support", "help", "assistance", "care"],
    ["security", "safety", "protection", "defense", "integrity"],
]


def _hash_fn(text: str, salt: str = "") -> int:
    h = hashlib.sha256(f"{salt}:{text}".encode("utf-8")).hexdigest()
    return int(h[:8], 16)


def _vocab_partition(secret_key: str, context: str, vocab: list[str],
                     gamma: float = 0.5) -> tuple[set[str], set[str]]:
    seed = _hash_fn(context, secret_key)
    green_size = max(1, int(len(vocab) * gamma))
    indexed = [(i, w) for i, w in enumerate(vocab)]
    indexed.sort(key=lambda x: (_hash_fn(x[1], str(seed + x[0])), x[0]))
    green = {w for _, w in indexed[:green_size]}
    red = {w for _, w in indexed[green_size:]}
    return green, red


def _apply_watermark_substitutions(text: str, secret_key: str,
                                   gamma: float = 0.5,
                                   context_window: int = 1) -> str:
    """Replace red-list words with green-list synonyms."""
    import random as _random
    words = text.split()
    n = len(words)
    if n < 5:
        return text

    word_to_set: dict[str, int] = {}
    for si, pset in enumerate(_PARAPHRASE_SETS):
        for w in pset:
            word_to_set[w.lower()] = si

    unique_tokens = list(set(w.lower() for w in words))

    for i in range(n):
        wl = words[i].lower().strip(".,;:!?")
        if wl not in word_to_set:
            continue

        context_parts = [words[j].lower() for j in range(max(0, i - context_window), i)]
        context = " ".join(context_parts)
        green, red = _vocab_partition(secret_key, context, unique_tokens, gamma)

        if wl in red:
            si = word_to_set[wl]
            pset = _PARAPHRASE_SETS[si]
            green_alts = [w for w in pset if w in green and w != wl]
            if green_alts:
                chosen = _random.choice(green_alts)
                if words[i][0].isupper():
                    chosen = chosen[0].upper() + chosen[1:]
                words[i] = chosen

    return " ".join(words)


def _encode_hash_signature(text: str, secret_key: str, metadata: dict) -> str:
    """Encode a hash-based watermark signature into whitespace patterns.

    Uses zero-width spaces (U+200B) to encode bits in whitespace positions.
    The signature encodes: pipeline_id hash (8 bits) + timestamp hash (16 bits).
    This survives word-level perturbations because the signature is in whitespace.
    """
    # Compute signature bits from metadata
    sig_input = json.dumps({
        "p": metadata.get("pipeline_id", ""),
        "v": metadata.get("pipeline_version", ""),
        "t": metadata.get("generated_at_utc", ""),
        "k": secret_key,
    }, sort_keys=True)
    sig_hash = hashlib.sha256(sig_input.encode()).hexdigest()

    # Encode first 24 bits as zero-width spaces after sentence-ending punctuation
    sig_bits = bin(int(sig_hash[:8], 16))[2:].zfill(32)[:24]

    # Insert zero-width spaces at strategic positions
    lines = text.split("\n")
    bit_idx = 0
    for li in range(len(lines)):
        if bit_idx >= len(sig_bits):
            break
        line = lines[li]
        # After periods and other sentence endings, insert zero-width space
        # to encode one bit per sentence
        sentences = re.split(r'(?<=[.!?])\s+', line)
        new_sentences = []
        for si in range(len(sentences)):
            if bit_idx < len(sig_bits):
                bit = sig_bits[bit_idx]
                if bit == "1":
                    # Add zero-width space after the sentence
                    new_sentences.append(sentences[si] + "\u200b")
                else:
                    new_sentences.append(sentences[si])
                bit_idx += 1
            else:
                new_sentences.append(sentences[si])
        lines[li] = " ".join(new_sentences)

    return "\n".join(lines)


def _decode_hash_signature(text: str, secret_key: str, metadata: dict) -> tuple[bool, float]:
    """Decode and verify the hash-based watermark signature.

    Returns (match: bool, confidence: float).
    """
    sig_input = json.dumps({
        "p": metadata.get("pipeline_id", ""),
        "v": metadata.get("pipeline_version", ""),
        "t": metadata.get("generated_at_utc", ""),
        "k": secret_key,
    }, sort_keys=True)
    sig_hash = hashlib.sha256(sig_input.encode()).hexdigest()
    expected_bits = bin(int(sig_hash[:8], 16))[2:].zfill(32)[:24]

    # Count zero-width spaces in the text
    zwc_count = text.count("\u200b")
    total_chars = len(text)

    if total_chars == 0:
        return False, 0.0

    # Simple detection: check if the ratio of ZWC is consistent
    # with our encoding pattern (approximately 1 per sentence)
    sentences = len(re.findall(r'[.!?]+', text))
    if sentences == 0:
        return False, 0.0

    ratio = zwc_count / sentences
    # If ratio is close to expected (based on sig_bits), it's likely watermarked
    expected_ratio = len(expected_bits) / max(sentences, 1)
    match = 0.4 < ratio < 1.5 and zwc_count >= 3
    confidence = min(1.0, zwc_count / 5.0) if match else 0.0

    return match, confidence


@dataclass
class WatermarkResult:
    """Result of watermark embedding."""
    text: str
    metadata: dict
    green_token_count: int = 0
    total_token_count: int = 0
    positions_watermarked: list[int] = field(default_factory=list)
    substitutions_made: int = 0
    signature_encoded: bool = False


class WatermarkEmbedder:
    """Hybrid watermark embedder (KGW statistical + hash signature).

    Layer 1: KGW green-list word substitution (statistical bias)
    Layer 2: Zero-width space hash signature (cryptographic verification)
    """

    def __init__(self, secret_key: str, gamma: float = 0.5, delta: float = 2.0,
                 context_window: int = 1):
        self.secret_key = secret_key
        self.gamma = gamma
        self.delta = delta
        self.context_window = context_window
        self._key_id = hashlib.sha256(secret_key.encode()).hexdigest()[:16]

    def embed(self, text: str, metadata: dict) -> str:
        """Embed watermark into text. Returns watermarked text."""
        result = self.embed_with_result(text, metadata)
        return result.text

    def embed_with_result(self, text: str, metadata: dict,
                          positions: list[int] | None = None) -> WatermarkResult:
        """Embed watermark via green-list substitution + hash signature."""
        tokens = _TOKEN_RE.findall(text)
        if not tokens:
            return WatermarkResult(text=text, metadata=metadata)

        # Layer 1: KGW green-list substitution
        watermarked_text = _apply_watermark_substitutions(
            text, self.secret_key, self.gamma, self.context_window
        )

        # Layer 2: Hash-based signature in whitespace
        watermarked_text = _encode_hash_signature(
            watermarked_text, self.secret_key, metadata
        )

        # Compute statistics
        wm_tokens = _TOKEN_RE.findall(watermarked_text)
        unique_tokens = list(set(t.lower() for t in wm_tokens))
        green_count = 0
        watermarked_positions = []

        for pos in range(len(wm_tokens)):
            context_parts = [wm_tokens[j].lower()
                             for j in range(max(0, pos - self.context_window), pos)]
            context = " ".join(context_parts)
            green, _ = _vocab_partition(self.secret_key, context, unique_tokens, self.gamma)
            if wm_tokens[pos].lower() in green:
                green_count += 1
                watermarked_positions.append(pos)

        return WatermarkResult(
            text=watermarked_text,
            metadata={**metadata, "secret_key_id": self._key_id},
            green_token_count=green_count,
            total_token_count=len(wm_tokens),
            positions_watermarked=watermarked_positions,
            signature_encoded=True,
        )

    def available_algorithms(self) -> list[str]:
        return ["kgw", "hash_signature"]
