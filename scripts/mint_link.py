"""Print an expiring live link for the deployed app.

Usage:  python scripts/mint_link.py [ttl_seconds]

Reads the access key from .access_key (never printed) and prints a URL whose
token stops working when the ttl runs out, so a link can be shared and expire.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app.guard import mint_token  # noqa: E402

BASE = "https://guruvu-telugu-tutor.onrender.com"


def main() -> None:
    key = pathlib.Path(__file__).resolve().parent.parent.joinpath(".access_key").read_text(encoding="utf-8").strip()
    if not key:
        raise SystemExit("no access key in .access_key")
    ttl = int(sys.argv[1]) if len(sys.argv) > 1 else 86400
    print(f"{BASE}/?key={mint_token(key, ttl)}")


if __name__ == "__main__":
    main()
