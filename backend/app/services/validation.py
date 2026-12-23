"""URL validation for the scan API.

Validation is purely syntactic. It never visits the URL.
"""

from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"http", "https"}
MAX_URL_LENGTH = 2048


class InvalidURLError(ValueError):
    """Raised when a submitted URL does not pass validation."""


def _is_ip(hostname: str) -> bool:
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        return False


def validate_url(url: str) -> str:
    """Validate a URL string and return the cleaned version.

    Rules:
      - must be a non-empty string
      - max length 2048 characters
      - no whitespace
      - scheme must be http:// or https://
      - must include a hostname (domain, IP or 'localhost')
    """
    if not isinstance(url, str) or not url.strip():
        raise InvalidURLError("URL must be a non-empty string")

    url = url.strip()
    if len(url) > MAX_URL_LENGTH:
        raise InvalidURLError(
            f"URL exceeds the maximum length of {MAX_URL_LENGTH} characters"
        )
    if any(ch.isspace() for ch in url):
        raise InvalidURLError("URL must not contain whitespace")

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise InvalidURLError(
            "Only http:// and https:// URLs are supported"
        )

    hostname = parsed.hostname
    if not hostname:
        raise InvalidURLError("URL must include a hostname")

    if not (hostname == "localhost" or "." in hostname or _is_ip(hostname)):
        raise InvalidURLError("URL hostname looks invalid")

    return url
