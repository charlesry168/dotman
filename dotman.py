#!/usr/bin/env python3
"""dotman — manage dotfiles via symlinks from a git repo."""

import os
import sys
import json
import shutil
import argparse
from pathlib import Path
from datetime import datetime


CONFIG_FILE = Path.home() / ".dotman.json"
DEFAULT_REPO = Path.home() / "dotfiles"


def load_config() -> dict:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text())
    return {"repo": str(DEFAULT_REPO), "links": {}, "backups": []}


def save_config(cfg: dict):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))


def resolve_home(p: str) -> Path:
    return Path(p).expanduser()


def backup_file(path: Path) -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = path.parent / f".{path.name}.dotman_backup_{ts}"
    shutil.copy2(str(path), str(backup))
    return backup


def cmd_init(args):
    repo = Path(args.repo).expanduser().resolve() if args.repo else DEFAULT_REPO
    cfg = load_config()
    cfg["repo"] = str(repo)
    save_config(cfg)
    print(f"✓ dotman initialized. Repo: {repo}")
    if not repo.exists():
        print(f"  Note: {repo} does not exist yet. Create it with `git init {repo}`.")


def cmd_add(args):
    cfg = load_config()
    repo = Path(cfg["repo"])
    source = resolve_home(args.file).resolve()

    if not source.exists():
        print(f"Error: {source} does not exist.", file=sys.stderr)
        sys.exit(1)
    if source.is_symlink():
        print(f"Error: {source} is already a symlink.", file=sys.stderr)
        sys.exit(1)

    # Determine destination in repo
    rel_name = args.name or source.name
    dest = repo / rel_name
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists() and not args.force:
        print(f"Error: {dest} already exists in repo. Use --force to overwrite.", file=sys.stderr)
        sys.exit(1)

    # Move file to repo, create symlink
    shutil.move(str(source), str(dest))
    source.symlink_to(dest)

    cfg["links"][str(source)] = str(dest)
    save_config(cfg)
    print(f"✓ Added: {source} → {dest}")


def cmd_link(args):
    cfg = load_config()
    repo = Path(cfg["repo"])
    backups = []

    # Determine what to link
    if args.file:
        # Link specific file from repo
        src = repo / args.file
        if not src.exists():
            print(f"Error: {src} not found in repo.", file=sys.stderr)
            sys.exit(1)
        dest_name = args.target or (Path.home() / f".{args.file}")
        dest = resolve_home(str(dest_name))
        targets = [(src, dest)]
    else:
        # Link all tracked files
        targets = [(Path(dest), Path(src)) for src, dest in cfg["links"].items()]
        # Also scan repo for files listed in a dotman.toml/manifest if present
        targets = [(Path(v), Path(k)) for k, v in cfg["links"].items()]

    linked = 0
    for src, dest in targets:
        if dest.is_symlink() and dest.resolve() == src.resolve():
            print(f"  → {dest} already linked")
            continue

        if dest.exists():
            if args.backup:
                b = backup_file(dest)
                backups.append(str(b))
                print(f"  ↩ Backed up: {b}")
            elif not args.force:
                print(f"  ! Skipping {dest} (exists, use --force or --backup)")
                continue
            dest.unlink() if dest.is_symlink() else dest.unlink()

        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.symlink_to(src)
        cfg["links"][str(dest)] = str(src)
        print(f"  ✓ Linked: {dest} → {src}")
        linked += 1

    if backups:
        cfg["backups"].extend(backups)
    save_config(cfg)
    print(f"\nLinked {linked} file(s).")


def cmd_unlink(args):
    cfg = load_config()
    source = resolve_home(args.file)

    if not source.is_symlink():
        print(f"Error: {source} is not a symlink managed by dotman.", file=sys.stderr)
        sys.exit(1)

    real = source.resolve()
    source.unlink()

    if args.restore:
        shutil.copy2(str(real), str(source))
        print(f"✓ Unlinked and restored: {source}")
    else:
        print(f"✓ Unlinked: {source} (original at {real})")

    cfg["links"].pop(str(source), None)
    save_config(cfg)


def cmd_status(args):
    cfg = load_config()
    repo = Path(cfg["repo"])
    print(f"Repo: {repo} {'(exists)' if repo.exists() else '(missing!)'}")
    print(f"Tracked links: {len(cfg['links'])}\n")

    ok = broken = 0
    for dest_str, src_str in cfg["links"].items():
        dest = Path(dest_str)
        src = Path(src_str)
        if dest.is_symlink() and dest.resolve() == src.resolve():
            status = "✓"
            ok += 1
        elif dest.is_symlink():
            status = "⚠ broken symlink"
            broken += 1
        elif dest.exists():
            status = "! not a symlink (file exists)"
            broken += 1
        else:
            status = "✗ missing"
            broken += 1
        print(f"  {status}  {dest} → {src}")

    print(f"\n{ok} OK, {broken} broken")


def cmd_list(args):
    cfg = load_config()
    for dest, src in cfg["links"].items():
        print(f"{dest} → {src}")


def main():
    parser = argparse.ArgumentParser(prog="dotman", description="Dotfile manager via symlinks")
    sub = parser.add_subparsers(dest="cmd")

    p_init = sub.add_parser("init", help="Initialize dotman with a repo path")
    p_init.add_argument("repo", nargs="?", help="Path to dotfiles repo")

    p_add = sub.add_parser("add", help="Move a file to the repo and replace with symlink")
    p_add.add_argument("file", help="File to add (e.g. ~/.bashrc)")
    p_add.add_argument("--name", help="Name in the repo (default: filename)")
    p_add.add_argument("--force", action="store_true")

    p_link = sub.add_parser("link", help="Create symlinks for tracked dotfiles")
    p_link.add_argument("file", nargs="?", help="Specific file from repo to link")
    p_link.add_argument("--target", help="Where to link (default: ~/.<filename>)")
    p_link.add_argument("--backup", action="store_true", help="Backup existing files")
    p_link.add_argument("--force", action="store_true", help="Overwrite existing")

    p_unlink = sub.add_parser("unlink", help="Remove symlink (optionally restore file)")
    p_unlink.add_argument("file", help="Symlink to remove")
    p_unlink.add_argument("--restore", action="store_true", help="Copy file back from repo")

    sub.add_parser("status", help="Show status of all tracked dotfiles")
    sub.add_parser("list", help="List all tracked dotfiles")

    args = parser.parse_args()
    if not args.cmd:
        parser.print_help()
        sys.exit(1)

    dispatch = {
        "init": cmd_init,
        "add": cmd_add,
        "link": cmd_link,
        "unlink": cmd_unlink,
        "status": cmd_status,
        "list": cmd_list,
    }
    dispatch[args.cmd](args)


if __name__ == "__main__":
    main()
