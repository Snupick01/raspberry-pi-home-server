#!/usr/bin/env python3
"""Verify a homelab archive, optionally staging only its Uptime Kuma data."""

import argparse
import gzip
import json
import os
import shutil
import sqlite3
import stat
import sys
import tarfile
import tempfile
import zlib
from contextlib import closing
from pathlib import Path


def verify_database(data):
    with (data / "db-config.json").open(encoding="utf-8") as config:
        settings = json.load(config)
        if not isinstance(settings, dict) or settings.get("type") != "sqlite":
            raise ValueError("Expected the Step 8 SQLite configuration")
    uri = (data / "kuma.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema = OFF")
        if db.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
            raise ValueError("SQLite integrity check failed")
        if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='monitor'").fetchone():
            raise ValueError("Kuma database is missing its monitor table")


def unpack(stream, home, data, stage):
    prefix = home.strip("/") + "/uptime-kuma/"
    required = {"compose.yaml", "data/db-config.json", "data/kuma.db"}
    seen = set()
    owners = []
    with tarfile.open(fileobj=stream, mode="r:") as archive:
        for member in archive:
            name = member.name
            if name.startswith("/") or ".." in name.split("/") or "\\" in name:
                raise ValueError("Unsafe path in backup")
            if not name.startswith(prefix):
                continue  # System settings never go into the restored directory.
            relative = name[len(prefix):]
            if relative not in ("compose.yaml", "data") and not relative.startswith("data/"):
                continue  # Older archives sometimes contain previous restore copies.
            if any(part in ("", ".", "..") for part in relative.split("/")):
                raise ValueError("Invalid Kuma path")
            if relative in seen or not (member.isdir() or member.isfile()):
                raise ValueError("Duplicate or unsupported Kuma entry")
            seen.add(relative)
            if relative in required and (not member.isfile() or not member.size):
                raise ValueError(f"Missing content in {relative}")
            if relative == "compose.yaml":
                continue
            if relative == "data" and not member.isdir():
                raise ValueError("Invalid Kuma data directory")
            target = data.parent / relative
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                # Exercise the same paths in both modes. Empty placeholders catch
                # file/directory conflicts without rewriting uploads at each check.
                with target.open("xb") as output:
                    if stage or relative in required or relative.startswith("data/kuma.db-"):
                        with archive.extractfile(member) as source:
                            shutil.copyfileobj(source, output)
            if stage:
                owners.append((target, member.uid, member.gid))

        # Tar readers can stop at the first zero block, before the gzip checksum.
        stream.seek(archive.offset)
        if stream.read(1024) != bytes(1024):
            raise ValueError("Missing tar end marker")
        while chunk := stream.read(1024 * 1024):
            if any(chunk):
                raise ValueError("Unexpected content after tar end marker")

    if not required.issubset(seen):
        raise ValueError("Backup is missing the Compose file, Kuma settings or database")
    verify_database(data)
    if stage and hasattr(os, "geteuid") and os.geteuid() == 0:
        for path, uid, gid in owners:
            os.chown(path, uid, gid, follow_symlinks=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "stage"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("home")
    parser.add_argument("destination", type=Path, nargs="?")
    args = parser.parse_args()
    stage = args.destination
    if (args.action == "stage") != (stage is not None):
        parser.error("Only stage requires a private empty destination")
    if stage and (stage.is_symlink() or not stage.is_dir() or any(stage.iterdir())):
        raise ValueError("Staging directory must be empty")
    if args.archive.is_symlink() or not args.archive.is_file():
        raise ValueError("Expected a regular backup file")

    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=stage) as scratch:
        data = Path(scratch) / "data"
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with os.fdopen(os.open(args.archive, flags), "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise ValueError("Expected a regular backup file")
            with gzip.GzipFile(fileobj=source) as stream:
                unpack(stream, args.home, data, stage is not None)
        if stage:
            data.rename(stage / "data")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, ValueError, tarfile.TarError, sqlite3.Error, zlib.error) as error:
        sys.exit(f"Backup verification failed: {error}")
