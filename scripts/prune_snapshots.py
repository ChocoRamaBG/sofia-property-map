#!/usr/bin/env python3
"""Delete superseded data copies from the hosting, keeping the newest three.

Authorized by the owner on 31.12.2026. For every kind of data in every city the
active copy and the three newest complete copies stay. Only directories with a
snapshot name directly inside a known "<kind>-snapshots" directory are touched.
A copy without a manifest can be an upload in progress and stays for a week.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import ssl
from datetime import datetime, timedelta, timezone
from ftplib import FTP_TLS, error_perm

from check_hosting_storage import entries
from city_profiles import PROFILES
from deploy_site_ftps import read_remote

KINDS = ("addresses", "boundary", "business", "cadastre", "company", "market", "planning", "registry")
KEEP = 3
POINTERS = {"boundary": "boundaries-active.json"}
UNFINISHED = timedelta(days=7)
SNAPSHOT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{7,80}")


def choose(copies: dict[str, datetime | None], active: str, now: datetime, seen: dict[str, datetime] | None = None) -> list[str]:
    """Names to delete. None marks a copy without a manifest."""
    if active not in copies or copies[active] is None:
        raise ValueError("The active copy is missing or incomplete; nothing is deleted")
    complete = sorted((name for name, moment in copies.items() if moment), key=lambda name: (copies[name], name), reverse=True)
    kept = {active, *complete[:KEEP]}
    return sorted(name for name, moment in copies.items() if name not in kept and (moment or (seen or {}).get(name, now)) < (now if moment else now - UNFINISHED))


def modified(ftp: FTP_TLS, path: str) -> datetime | None:
    """When the copy was finished. Plots and registers keep the manifest in the
    active pointer, so their index stands for it. An upload in progress is
    always the newest copy and is therefore never chosen."""
    for name in ("manifest.json", "index.json", "index.tsv"):
        try:
            answer = ftp.sendcmd(f"MDTM {path}/{name}")
        except error_perm as error:
            if str(error).startswith("550"):
                continue
            raise
        return datetime.strptime(answer.split()[1][:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    return None


def delete(ftp: FTP_TLS, directory: str, depth: int = 0) -> int:
    if depth > 2:
        raise ValueError("Unexpected nesting in a data copy")
    freed = 0
    for name, folder, length in entries(ftp, directory):
        if folder:
            freed += delete(ftp, f"{directory}/{name}", depth + 1)
        else:
            ftp.delete(f"{directory}/{name}")
            freed += length
    ftp.cwd("/")
    ftp.rmd(directory)
    return freed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delete", action="store_true", help="Without this the copies are only listed")
    args = parser.parse_args()
    now, freed = datetime.now(timezone.utc), 0
    with FTP_TLS(context=ssl.create_default_context(), timeout=90) as ftp:
        ftp.connect(os.environ["FTP_HOST"], 21)
        ftp.login(os.environ["FTP_USER"], os.environ["FTP_PASSWORD"])
        ftp.prot_p()
        for private in sorted({profile.private for profile in PROFILES.values()}):
            names = {name: folder for name, folder, _ in entries(ftp, private)}
            for kind in KINDS:
                root = f"{private}/{kind}-snapshots"
                if not names.get(f"{kind}-snapshots"):
                    continue
                pointer = POINTERS.get(kind, f"{kind}-active.json")
                if pointer not in names:
                    print(f"{root}: no active pointer, left alone")
                    continue
                active = json.loads(read_remote(ftp, f"{private}/{pointer}", 1024 * 1024)).get("snapshot_id", "")
                folders = [name for name, folder, _ in entries(ftp, root) if folder]
                if not SNAPSHOT.fullmatch(active) or not all(map(SNAPSHOT.fullmatch, folders)):
                    raise ValueError(f"Unexpected names in {root}")
                copies = {name: modified(ftp, f"{root}/{name}") for name in folders}
                unwanted = choose(copies, active, now)
                size = 0
                for name in unwanted:
                    # Read again: a new publication must never lose its copy.
                    if json.loads(read_remote(ftp, f"{private}/{pointer}", 1024 * 1024)).get("snapshot_id") == name:
                        raise ValueError("The active copy changed during the clean-up")
                    size += delete(ftp, f"{root}/{name}") if args.delete else sum(length for _, folder, length in entries(ftp, f"{root}/{name}") if not folder)
                freed += size
                print(f"{root[len('/htdocs/'):]}: {len(folders)} copies, {len(unwanted)} {'deleted' if args.delete else 'to delete'} ({size / 1e6:,.0f} MB); unfinished {sum(1 for value in copies.values() if value is None)}", flush=True)
    print(f"{'Freed' if args.delete else 'Would free'} {freed / 1e6:,.0f} MB")


if __name__ == "__main__":
    main()
