#!/usr/bin/env python3
"""Create only the relative library symlinks declared by the pinned PG package."""

import json
import os
from pathlib import Path
import sys


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: hydrate_postgres_symlinks.py <linux-x64-package-root>")

    package_root = Path(sys.argv[1]).resolve(strict=True)
    native_root = (package_root / "native").resolve(strict=True)
    manifest = native_root / "pg-symlinks.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))

    for entry in entries:
        source = (package_root / entry["source"]).resolve(strict=True)
        target = package_root / entry["target"]
        target_parent = target.parent.resolve(strict=True)
        target = target_parent / target.name

        if not source.is_relative_to(native_root) or not target_parent.is_relative_to(native_root):
            raise SystemExit(f"Refusing symlink outside package native tree: {entry!r}")
        if not source.is_file():
            raise SystemExit(f"Missing PostgreSQL library source: {source}")

        relative_source = os.path.relpath(source, target_parent)
        if target.is_symlink():
            if os.readlink(target) != relative_source:
                raise SystemExit(f"Unexpected existing symlink: {target}")
        elif target.exists():
            raise SystemExit(f"Unexpected existing non-symlink: {target}")
        else:
            target.symlink_to(relative_source)

    print(f"Verified {len(entries)} relative library symlinks in {native_root}")


if __name__ == "__main__":
    main()
