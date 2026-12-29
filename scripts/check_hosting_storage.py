#!/usr/bin/env python3
"""Fail before the published copies fill the hosting account. Read-only."""
from __future__ import annotations

import os
import ssl
from ftplib import FTP_TLS

from city_profiles import PRIVATE_ROOT, PROFILES

LIMIT = 4_000_000_000  # The hosting plan has 5 GB, also used by the site itself.


def entries(ftp: FTP_TLS, path: str) -> list[tuple[str, bool, int]]:
    lines = []
    ftp.cwd(path)
    ftp.retrlines("LIST -a", lines.append)
    found = []
    for line in lines:
        part = line.split(None, 8)
        if len(part) == 9 and part[8] not in (".", ".."):
            found.append((part[8], part[0].startswith("d"), int(part[4])))
    return found


def size(ftp: FTP_TLS, path: str, depth: int = 0) -> int:
    if depth > 4:
        raise ValueError("Unexpected nesting of published data")
    return sum(size(ftp, f"{path}/{name}", depth + 1) if folder else length for name, folder, length in entries(ftp, path))


def main() -> None:
    with FTP_TLS(context=ssl.create_default_context(), timeout=90) as ftp:
        ftp.connect(os.environ["FTP_HOST"], 21)
        ftp.login(os.environ["FTP_USER"], os.environ["FTP_PASSWORD"])
        ftp.prot_p()
        roots = {profile.private for profile in PROFILES.values()}
        total = 0
        for root in sorted(roots):
            for name, folder, length in entries(ftp, root):
                if f"{root}/{name}" == f"{PRIVATE_ROOT}/cities":
                    continue
                used = size(ftp, f"{root}/{name}") if folder else length
                total += used
                if folder:
                    print(f"{root[len('/htdocs/'):]}/{name}: {used / 1e6:,.0f} MB")
    print(f"Published data: {total / 1e6:,.0f} MB")
    if total > LIMIT:
        raise SystemExit("The published copies are close to the hosting limit; older ones need a decision")


if __name__ == "__main__":
    main()
