"""
Rule-based product routing: guess ZIA / ZPA / ZDX from the question so retrieval can be
scoped without the user setting `product_filter`.

Deliberately conservative: it returns a product only when the question's keywords point to
exactly one product. Anything ambiguous or generic returns None (search everything).
"""

import re

# Lowercase keyword/phrase -> product slug. Word-boundary matched.
KEYWORDS: dict[str, tuple[str, ...]] = {
    "zpa": (
        "zpa",
        "private access",
        "app connector",
        "app connectors",
        "application segment",
        "segment group",
        "server group",
        "connector group",
        "browser access",
        "microtunnel",
    ),
    "zia": (
        "zia",
        "internet access",
        "ssl inspection",
        "ssl/tls inspection",
        "pac file",
        "url filtering",
        "cloud firewall",
        "nss",
        "sandbox",
        "dlp",
    ),
    "zdx": (
        "zdx",
        "digital experience",
        "web probe",
        "cloud path",
        "zdx score",
    ),
}

_PATTERNS = {
    product: re.compile(r"\b(?:" + "|".join(re.escape(k) for k in words) + r")\b")
    for product, words in KEYWORDS.items()
}


def detect_product(query: str) -> str | None:
    """Return 'zia' | 'zpa' | 'zdx' if exactly one product is indicated, else None."""
    text = query.lower()
    matched = [product for product, pattern in _PATTERNS.items() if pattern.search(text)]
    return matched[0] if len(matched) == 1 else None
