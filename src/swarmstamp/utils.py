from __future__ import annotations

import hashlib
import re
from pathlib import Path

VERSION = "0.1.0"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slugify(path: Path, customer: str | None = None) -> str:
    base = path.stem.lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-") or "support-thread"
    if customer:
        cust = re.sub(r"[^a-z0-9]+", "-", customer.lower()).strip("-")
        if cust and not base.startswith(cust):
            return f"{cust}-{base}"
    return base
