"""Tests for dotman dotfile manager."""
import json
import os
import sys
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

# Use a temp home for testing
TMPDIR = Path(tempfile.mkdtemp())

# Patch home and config
import unittest.mock as mock
sys.path.insert(0, str(Path(__file__).parent.parent))

import dotman as dm


def setup_env(tmp: Path):
    """Set up a clean test environment."""
    repo = tmp / "dotfiles"
    repo.mkdir(parents=True)
    cfg = {"repo": str(repo), "links": {}, "backups": []}
    config_file = tmp / ".dotman.json"
    config_file.write_text(json.dumps(cfg))
    return repo, config_file, cfg


def test_init_creates_config(tmp_path):
    config_path = tmp_path / ".dotman.json"
    with mock.patch.object(dm, "CONFIG_FILE", config_path):
        dm.cmd_init(SimpleNamespace(repo=str(tmp_path / "dotfiles")))
        assert config_path.exists()
        cfg = json.loads(config_path.read_text())
        assert "dotfiles" in cfg["repo"]


def test_add_moves_and_symlinks(tmp_path):
    repo = tmp_path / "dotfiles"
    repo.mkdir()
    config_path = tmp_path / ".dotman.json"
    config_path.write_text(json.dumps({"repo": str(repo), "links": {}, "backups": []}))

    # Create a fake dotfile
    dotfile = tmp_path / ".bashrc"
    dotfile.write_text("# bashrc content")

    with mock.patch.object(dm, "CONFIG_FILE", config_path):
        dm.cmd_add(SimpleNamespace(file=str(dotfile), name=".bashrc", force=False))

    # File should be in repo
    assert (repo / ".bashrc").exists()
    assert (repo / ".bashrc").read_text() == "# bashrc content"
    # Original should now be a symlink
    assert dotfile.is_symlink()
    assert dotfile.resolve() == (repo / ".bashrc").resolve()


def test_status_shows_ok(tmp_path):
    repo = tmp_path / "dotfiles"
    repo.mkdir()
    config_path = tmp_path / ".dotman.json"

    # Create real file in repo + symlink
    dotfile = tmp_path / ".vimrc"
    real = repo / ".vimrc"
    real.write_text("set number")
    dotfile.symlink_to(real)

    config_path.write_text(json.dumps({
        "repo": str(repo),
        "links": {str(dotfile): str(real)},
        "backups": [],
    }))

    with mock.patch.object(dm, "CONFIG_FILE", config_path):
        import io
        from contextlib import redirect_stdout
        f = io.StringIO()
        with redirect_stdout(f):
            dm.cmd_status(SimpleNamespace())
        out = f.getvalue()
        assert "1 OK" in out


def test_unlink_removes_symlink(tmp_path):
    repo = tmp_path / "dotfiles"
    repo.mkdir()
    config_path = tmp_path / ".dotman.json"

    real = repo / ".tmux.conf"
    real.write_text("bind r source-file ~/.tmux.conf")
    link = tmp_path / ".tmux.conf"
    link.symlink_to(real)

    config_path.write_text(json.dumps({
        "repo": str(repo),
        "links": {str(link): str(real)},
        "backups": [],
    }))

    with mock.patch.object(dm, "CONFIG_FILE", config_path):
        dm.cmd_unlink(SimpleNamespace(file=str(link), restore=False))

    assert not link.exists()


def test_unlink_restore(tmp_path):
    repo = tmp_path / "dotfiles"
    repo.mkdir()
    config_path = tmp_path / ".dotman.json"

    real = repo / ".gitconfig"
    real.write_text("[user]\n  name = Carl")
    link = tmp_path / ".gitconfig"
    link.symlink_to(real)

    config_path.write_text(json.dumps({
        "repo": str(repo),
        "links": {str(link): str(real)},
        "backups": [],
    }))

    with mock.patch.object(dm, "CONFIG_FILE", config_path):
        dm.cmd_unlink(SimpleNamespace(file=str(link), restore=True))

    assert link.exists()
    assert not link.is_symlink()
    assert link.read_text() == "[user]\n  name = Carl"


def test_list(tmp_path):
    config_path = tmp_path / ".dotman.json"
    config_path.write_text(json.dumps({
        "repo": str(tmp_path / "dotfiles"),
        "links": {"/home/carl/.bashrc": str(tmp_path / "dotfiles/.bashrc")},
        "backups": [],
    }))
    import io
    from contextlib import redirect_stdout
    with mock.patch.object(dm, "CONFIG_FILE", config_path):
        f = io.StringIO()
        with redirect_stdout(f):
            dm.cmd_list(SimpleNamespace())
        assert ".bashrc" in f.getvalue()
