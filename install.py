"""Install zhist without a package manager."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _staged(prefix: Path, destdir: Path | None) -> Path:
    """Return ``prefix`` rooted under ``destdir`` (for packaging)."""
    if destdir is None:
        return prefix
    return destdir / prefix.relative_to(prefix.anchor)


def _make_directory(path: Path) -> None:
    if path.is_dir():
        return
    path.mkdir(parents=True, exist_ok=True)
    print(f"  created directory {path}")


def _check_writable(root: Path) -> None:
    """Exit with guidance when ``root`` cannot be written, before changing anything."""
    existing = root
    while not existing.exists() and existing != existing.parent:
        existing = existing.parent
    reason = None
    try:
        if os.statvfs(existing).f_flag & os.ST_RDONLY:
            reason = "is on a read-only file system"
    except (AttributeError, OSError):
        pass
    if reason is None and not os.access(existing, os.W_OK):
        reason = "is not writable by this user"
    if reason:
        raise SystemExit(
            f"error: {existing} {reason}.\n"
            "Choose a writable location, for example:\n"
            '  python install.py --prefix "$HOME/.local"\n'
            "or remount the file system read/write (or use a user with write access) "
            "and run the installer again."
        )


def _copy(source: Path, destination: Path, mode: int) -> str:
    """Copy ``source`` to ``destination`` and report whether it was new or replaced."""
    existed = destination.exists()
    shutil.copyfile(source, destination)
    destination.chmod(mode)
    action = "updated" if existed else "installed"
    print(f"  {action} {destination} (mode {mode:04o})")
    return action


def _tag(paths: list[Path]) -> int:
    """Tag ``paths`` as ISO8859-1 with ``chtag``; return the number tagged."""
    chtag = shutil.which("chtag")
    if chtag is None:
        print("warning: chtag not found; installed files were not tagged", file=sys.stderr)
        return 0
    print(f"Tagging {len(paths)} file(s) as ISO8859-1 with {chtag}")
    tagged = 0
    for path in paths:
        result = subprocess.run(
            [chtag, "-tc", "ISO8859-1", str(path)],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or f"exit status {result.returncode}"
            print(f"warning: unable to tag {path}: {detail}", file=sys.stderr)
        else:
            tagged += 1
            print(f"  tagged {path}")
    return tagged


def install(prefix: Path, destdir: Path | None = None) -> None:
    if not prefix.is_absolute():
        raise SystemExit("installation prefix must be an absolute path")

    source = Path(__file__).resolve().parent
    root = _staged(prefix, destdir)
    bin_dir = root / "bin"
    man_dir = root / "share" / "man" / "man1"

    print(f"Installing zhist from {source}")
    print(f"Prefix: {prefix}")
    if destdir is not None:
        print(f"Staging under: {destdir}")

    _check_writable(root)
    print("Creating directories")
    for directory in (bin_dir, man_dir):
        _make_directory(directory)

    executable = bin_dir / "zhist"
    manpage = man_dir / "zhist.1"
    print("Installing executable and manual page")
    _copy(source / "zhist.py", executable, 0o755)
    _copy(source / "zhist.1", manpage, 0o644)

    tagged = _tag([executable, manpage])

    print()
    print(f"Installed zhist under {root}")
    print(f"  1 executable, 1 manual page" + (f", {tagged} file(s) tagged" if tagged else ""))
    print(f"Make sure {prefix / 'bin'} is first on PATH, then run: hash -r")
    print("To index the manual page, run: mandb")


def uninstall(prefix: Path, destdir: Path | None = None) -> None:
    if not prefix.is_absolute():
        raise SystemExit("installation prefix must be an absolute path")

    root = _staged(prefix, destdir)
    print(f"Uninstalling zhist from {root}")
    removed = 0
    targets = (
        root / "bin" / "zhist",
        root / "share" / "man" / "man1" / "zhist.1",
    )
    for target in targets:
        if target.is_file():
            target.unlink()
            removed += 1
            print(f"  removed {target}")
        else:
            print(f"  not found {target}")

    print()
    print(f"Removed zhist from {root} ({removed} item(s) removed)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Install zhist without pip")
    parser.add_argument(
        "--prefix",
        default=os.environ.get("PREFIX", "/usr/local"),
        help="installation prefix (default: PREFIX or /usr/local)",
    )
    parser.add_argument(
        "--destdir",
        default=os.environ.get("DESTDIR"),
        help="stage the installation under this directory (default: DESTDIR)",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="remove a previous installation instead of installing",
    )
    arguments = parser.parse_args()
    prefix = Path(arguments.prefix).expanduser()
    destdir = Path(arguments.destdir).expanduser() if arguments.destdir else None
    action = uninstall if arguments.uninstall else install
    try:
        action(prefix, destdir)
    except OSError as exc:
        raise SystemExit(
            f"error: {exc}\n"
            "If the prefix is read-only or not writable, use --prefix with a writable directory."
        ) from exc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
