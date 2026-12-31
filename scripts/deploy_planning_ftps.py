#!/usr/bin/env python3
"""Publish a planning snapshot over verified FTPS: new files first, pointer last.

Published snapshots are never changed or deleted. A snapshot equal to the active
one is not uploaded again, and a register that lost a fifth of its records is
refused, because it was probably read incompletely.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import ssl
from ftplib import FTP_TLS, error_perm
from pathlib import Path
from uuid import uuid4

from city_profiles import CITY, PRIVATE_ROOT, ensure_city_directory
from deploy_site_ftps import read_remote
from planning_registers import MAX_FILE_BYTES
from site_news import growth_update, record

PRIVATE = CITY.private
KIND = "planning"  # Also used for the company register, which all cities share.
NAME = re.compile(r"(?:index\.txt|plots-[0-9]{3}\.json|list-[a-z]+-[0-9]{2}\.jsonl|names-[0-9]{3}\.json|map\.json)\.gz")


def read_pointer(payload: bytes) -> dict:
    value = json.loads(payload)
    if set(value) != {"version", "snapshot_id", "manifest_sha256"} or value["version"] != 1 or not re.fullmatch(r"[a-f0-9]{32}", value["snapshot_id"]) or not re.fullmatch(r"[a-f0-9]{64}", value["manifest_sha256"]):
        raise ValueError("Invalid planning pointer")
    return value


def read_candidate(root: Path, kind: str = KIND) -> tuple[dict, bytes, bytes, dict[str, bytes]]:
    pointer_payload, manifest_payload = (root / f"{kind}-active.json").read_bytes(), (root / "manifest.json").read_bytes()
    pointer = read_pointer(pointer_payload)
    manifest = json.loads(manifest_payload)
    if hashlib.sha256(manifest_payload).hexdigest() != pointer["manifest_sha256"] or manifest["snapshot_id"] != pointer["snapshot_id"]:
        raise ValueError("Planning pointer and manifest differ")
    files = {}
    for name, evidence in manifest["files"].items():
        payload = (root / name).read_bytes()
        if not NAME.fullmatch(name) or len(payload) > MAX_FILE_BYTES or len(payload) != evidence["bytes"] or hashlib.sha256(payload).hexdigest() != evidence["sha256"]:
            raise ValueError("Planning file does not match its manifest")
        files[name] = payload
    return manifest, manifest_payload, pointer_payload, files


def check_continuity(previous: dict | None, candidate: dict) -> None:
    now = {row["code"]: row["records"] for row in candidate["registers"]}
    for row in (previous or {}).get("registers", []):
        if now.get(row["code"], 0) < row["records"] * 0.8:
            raise ValueError(f"The {row['code']} register lost over a fifth of its records; refusing publication")


def put(ftp: FTP_TLS, remote: str, payload: bytes) -> None:
    ftp.storbinary(f"STOR {remote}", io.BytesIO(payload))
    if read_remote(ftp, remote, len(payload)) != payload:
        raise ValueError("Uploaded planning file differs")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--kind", choices=["planning", "company", "addresses", "builders"], default=KIND)
    args = parser.parse_args()
    news = {"addresses": "companies", "planning": "planning"}.get(args.kind)
    kind, private = args.kind, PRIVATE_ROOT if args.kind == "company" else PRIVATE
    active_path, snapshots = f"{private}/{kind}-active.json", f"{private}/{kind}-snapshots"
    manifest, manifest_payload, pointer_payload, files = read_candidate(args.input, kind)
    credentials = [os.environ.get(key, "") for key in ("FTP_HOST", "FTP_USER", "FTP_PASSWORD")]
    if not all(credentials) or any("\r" in value or "\n" in value for value in credentials):
        raise ValueError("Valid FTP_HOST, FTP_USER and FTP_PASSWORD are required")
    with FTP_TLS(context=ssl.create_default_context(), timeout=90) as ftp:
        ftp.connect(credentials[0], 21)
        ftp.login(*credentials[1:])
        ftp.prot_p()
        protection = read_remote(ftp, f"{PRIVATE_ROOT}/.htaccess", 16 * 1024).decode("utf-8")
        if not re.search(r"(?im)^\s*(?:deny\s+from\s+all|require\s+all\s+denied)\s*$", protection):
            raise ValueError("Private hosting directory lacks HTTP access protection")
        if kind != "company":
            ensure_city_directory(ftp)
        names = {name.rstrip("/").rsplit("/", 1)[-1] for name in ftp.nlst(private)}
        before = read_remote(ftp, active_path, 1024) if f"{kind}-active.json" in names else None
        previous = None
        if before is not None:
            active = read_pointer(before)
            hosted = read_remote(ftp, f"{snapshots}/{active['snapshot_id']}/manifest.json", 512 * 1024)
            if hashlib.sha256(hosted).hexdigest() != active["manifest_sha256"]:
                raise ValueError("Hosted planning manifest failed its check")
            previous = json.loads(hosted)
            if active["snapshot_id"] == manifest["snapshot_id"]:
                print("Nothing has changed")
                if news:
                    record(ftp, news, None)
                return
        check_continuity(previous, manifest)
        if f"{kind}-snapshots" not in names:
            ftp.mkd(snapshots)
        # The time makes a repeated attempt use a new directory after a failure.
        directory = f"{snapshots}/{manifest['snapshot_id']}"
        try:
            ftp.mkd(directory)
        except error_perm:
            print("Completing an earlier interrupted upload of the same snapshot")
        for position, (name, payload) in enumerate(sorted(files.items()), 1):
            put(ftp, f"{directory}/{name}", payload)
            if position % 50 == 0 or position == len(files):
                print(f"Uploaded and verified {position}/{len(files)} files", flush=True)
        put(ftp, f"{directory}/manifest.json", manifest_payload)
        temporary = f"{active_path}.{uuid4().hex}.pending"
        put(ftp, temporary, pointer_payload)
        if (read_remote(ftp, active_path, 1024) if before is not None else None) != before:
            raise ValueError("The planning pointer changed during the upload")
        if before is not None:
            put(ftp, f"{private}/{kind}-active.{uuid4().hex}.previous.json", before)
        ftp.rename(temporary, active_path)
        if read_remote(ftp, active_path, 1024) != pointer_payload:
            raise ValueError("The planning pointer was not activated")
        print(f"Published {kind} snapshot {manifest['snapshot_id']}")
        if news:
            record(ftp, news, growth_update(previous, manifest))


if __name__ == "__main__":
    main()
