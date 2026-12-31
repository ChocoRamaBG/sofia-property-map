#!/usr/bin/env python3
"""Prepare the names that the Burgas registers publish for private clients.

Run it only on the owner's computer, on the file saved from data.egov.bg. The
result goes to private/cities/burgas/people-names.json.gz on the hosting, never
to GitHub: the site shows a name for one plot after the password and has no
search by it. Nothing about the names is printed.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
from collections import Counter
from pathlib import Path

import burgas_registers as registers
from build_registry_snapshot import MAX_LOCAL_BYTES, read_json

FILE = "people-names.json.gz"


def names(captured: dict) -> dict[str, list[str]]:
    registers.check_complete(captured)
    people = {}
    for file in captured["files"]:
        registers.documents(file, captured["captured_at"], Counter(), people)
    # A personal number would never be shown, wherever a register states it.
    return {document: [re.sub(r"(?<!\d)\d{10}(?!\d)", "", name).strip() for name in found] for document, found in people.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(FILE))
    args = parser.parse_args()
    people = names(read_json(args.input, MAX_LOCAL_BYTES))
    args.output.write_bytes(gzip.compress(json.dumps(people, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), 9, mtime=0))
    print(f"{len(people)} documents, {args.output.stat().st_size:,} bytes: upload as private/cities/burgas/{FILE}")


if __name__ == "__main__":
    main()
