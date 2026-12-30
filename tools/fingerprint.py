#!/usr/bin/env python3
"""fingerprint.py - prove the code under test was not changed.

Run from your repository root:   python tools/fingerprint.py

Prints a SHA-256 fingerprint for each file in refund_engine/ and one combined
fingerprint. Line endings are normalised first, so Windows and Linux
checkouts give the same result. Compare the combined value with the one in
the task README.
"""
import hashlib
import sys
from pathlib import Path


def main():
    package = Path.cwd() / "refund_engine"
    if not package.is_dir():
        print("Run this from your repository root (the folder that holds refund_engine/).")
        return 1
    combined = hashlib.sha256()
    for path in sorted(package.glob("*.py")):
        data = path.read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha256(data).hexdigest()
        combined.update(f"{path.name}:{digest}\n".encode())
        print(f"{digest[:16]}  refund_engine/{path.name}")
    print(f"combined fingerprint: {combined.hexdigest()[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
