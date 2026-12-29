#!/usr/bin/env python3
"""Store the hash of NAMES_PASSWORD in the private hosting directory.

The password itself is never uploaded, stored or printed. While the secret is
empty the names of private clients cannot be shown to anybody.
"""
from __future__ import annotations

import io
import os
import re
import ssl
import subprocess
from ftplib import FTP_TLS, error_perm
from uuid import uuid4

from city_profiles import PRIVATE_ROOT
from deploy_site_ftps import read_remote, verify_remote

NAME = "people-access.php"
MIN_LENGTH = 12


def php(code: str, *values: str) -> str:
    return subprocess.run(["php", "-r", code], input="\n".join(values), capture_output=True, text=True, check=True).stdout


def config(password: str, current: bytes) -> bytes:
    """The file to store; an unchanged password keeps its hash and open sessions."""
    if not password:
        return b"<?php\nreturn ['password_hash' => null];\n"
    # Each problem has its own message; none states the length or the content.
    if "\n" in password or "\r" in password:
        raise ValueError("NAMES_PASSWORD must be one line")
    if len(password) < MIN_LENGTH:
        raise ValueError(f"NAMES_PASSWORD is too short: use {MIN_LENGTH} or more characters")
    if len(password.encode()) > 72:
        raise ValueError("NAMES_PASSWORD is too long: use at most 72 Latin or 36 Cyrillic characters")
    if password == os.environ.get("FTP_PASSWORD"):
        raise ValueError("NAMES_PASSWORD must differ from the hosting password")
    known = re.search(rb"'(\$2y\$[0-9]{2}\$[./A-Za-z0-9]{53})'", current)
    if known and php("[$p,$h]=explode(\"\\n\",stream_get_contents(STDIN)); echo password_verify($p,$h)?'yes':'no';", password, known[1].decode()) == "yes":
        return current
    value = php("echo password_hash(stream_get_contents(STDIN), PASSWORD_BCRYPT, ['cost'=>11]);", password)
    if not re.fullmatch(r"\$2y\$[0-9]{2}\$[./A-Za-z0-9]{53}", value):
        raise ValueError("The password could not be hashed")
    return f"<?php\nreturn ['password_hash' => '{value}'];\n".encode()


def main() -> None:
    credentials = [os.environ.get(key, "") for key in ("FTP_HOST", "FTP_USER", "FTP_PASSWORD")]
    if not all(credentials):
        raise ValueError("FTP_HOST, FTP_USER and FTP_PASSWORD are required")
    with FTP_TLS(context=ssl.create_default_context(), timeout=60) as ftp:
        ftp.connect(credentials[0], 21)
        ftp.login(credentials[1], credentials[2])
        ftp.prot_p()
        protection = read_remote(ftp, f"{PRIVATE_ROOT}/.htaccess", 4096)
        if not re.search(rb"(?im)^\s*(?:Require all denied|Deny from all)\s*$", protection):
            raise ValueError("The private directory is not protected")
        remote = f"{PRIVATE_ROOT}/{NAME}"
        try:
            current = read_remote(ftp, remote, 4096)
        except error_perm as error:
            if not str(error).startswith("550"):
                raise
            current = b""
        # Pasting a secret often adds a line break or a space around it.
        payload = config(os.environ.get("NAMES_PASSWORD", "").strip(), current)
        if payload != current:
            temporary = f"{remote}.{uuid4().hex}.pending"
            ftp.storbinary(f"STOR {temporary}", io.BytesIO(payload))
            verify_remote(ftp, temporary, payload)
            ftp.rename(temporary, remote)
            verify_remote(ftp, remote, payload)
    print("Names of private clients: " + ("password set" if b"null" not in payload else "no password set, nobody can see them"))


if __name__ == "__main__":
    main()
