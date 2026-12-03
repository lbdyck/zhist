"""Install zhist without a package manager."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def install(prefix: Path) -> None:
    if not prefix.is_absolute():
        raise SystemExit("installation prefix must be an absolute path")

    source = Path(__file__).resolve().parent
    bin_dir = prefix / "bin"
    man_dir = prefix / "share" / "man" / "man1"
    bin_dir.mkdir(parents=True, exist_ok=True)
    man_dir.mkdir(parents=True, exist_ok=True)

    executable = bin_dir / "zhist"
    manpage = man_dir / "zhist.1"
    shutil.copyfile(source / "zhist.py", executable)
    executable.chmod(0o755)
    shutil.copyfile(source / "zhist.1", manpage)
    manpage.chmod(0o644)

    chtag = shutil.which("chtag")
    if chtag is None:
        print("warning: chtag not found; installed files were not tagged", file=sys.stderr)
    else:
        for path in (executable, manpage):
            subprocess.run(
                [chtag, "-tc", "ISO8859-1", str(path)],
                check=True,
            )

    print(f"Installed zhist under {prefix}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Install zhist without pip")
    parser.add_argument(
        "--prefix",
        default=os.environ.get("PREFIX", "/usr/local"),
        help="installation prefix (default: PREFIX or /usr/local)",
    )
    arguments = parser.parse_args()
    install(Path(arguments.prefix).expanduser())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
