#!/usr/bin/env python3
"""The company that builds on each plot, as a short label for the map.

Taken from the newest building permit for a new building that names a company
or a public body, otherwise from the newest other permit, certificate or design
visa. Permits for cables and pipes and private clients are never included. The full documents stay the source; this is only a list.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from city_profiles import CITY

SHARDS = 16
ORDER = ("projecting_visas", "exploitation_certificates", "building_permits")
MAX_PLOTS = 12  # A cable or a street crosses many plots and says nothing about them.


def clients(documents: list[dict]) -> list[list]:
    lines = "".join(json.dumps({"source_code": document["source_code"], "raw_fields": document["raw_fields"]}, ensure_ascii=False) + "\n" for document in documents)
    answer = subprocess.run([os.environ.get("SOFIA_PHP_BINARY", "php"), str(Path(__file__).with_suffix(".php"))], input=lines, capture_output=True, text=True, check=True).stdout.splitlines()
    if len(answer) != len(documents):
        raise ValueError("Not every document was read")
    return [json.loads(line) for line in answer]


def choose(documents: list[dict], names: list[list]) -> dict[str, list]:
    best = {}
    for document, (found, new) in zip(documents, names, strict=True):
        plots = {plot for plot in document["cadastral_ids"] if CITY.cadastral_id.fullmatch(plot)}
        if not found or len(plots) > MAX_PLOTS or document["source_code"] not in ORDER:
            continue
        rank = (new, ORDER.index(document["source_code"]), document.get("issued_at") or "", document["document_hash"])
        for plot in plots:
            if plot not in best or rank > best[plot][0]:
                best[plot] = (rank, [found[0], len(found) - 1])
    return {plot: label for plot, (_, label) in best.items()}


def region(plot: str) -> str:
    return plot.rsplit(".", 1)[0]


def build(labels: dict[str, list], generated_at: str) -> dict[str, bytes]:
    shards = defaultdict(lambda: defaultdict(dict))
    for plot, label in labels.items():
        shards[hashlib.sha256(region(plot).encode()).digest()[0] % SHARDS][region(plot)][plot] = label
    files = {f"names-{number:03d}.json.gz": gzip.compress(json.dumps(shards[number], ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode(), 9, mtime=0) for number in range(SHARDS)}
    evidence = {name: {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()} for name, payload in sorted(files.items())}
    identity = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()[:32]
    manifest = json.dumps({"version": 1, "snapshot_id": identity, "city": CITY.key, "generated_at": generated_at, "registers": [{"code": "builders", "records": len(labels)}], "files": evidence}, sort_keys=True).encode()
    pointer = json.dumps({"version": 1, "snapshot_id": identity, "manifest_sha256": hashlib.sha256(manifest).hexdigest()}, sort_keys=True).encode()
    return files | {"manifest.json": manifest, "builders-active.json": pointer}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    documents = json.loads(args.registry.read_bytes())["documents"]
    labels = choose(documents, clients(documents))
    print(f"{CITY.key}: {len(documents)} documents, {len(labels)} plots with a company or public body")
    if len(labels) < 100:
        raise ValueError("Too few plots have a builder")
    args.output.mkdir(parents=True)
    for name, payload in build(labels, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")).items():
        (args.output / name).write_bytes(payload)


if __name__ == "__main__":
    main()
