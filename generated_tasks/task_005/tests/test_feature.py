import os
import pytest
from pathlib import Path
import click.testing


def test_isolated_filesystem_initial_files():
    runner = click.testing.CliRunner()

    initial_files = {
        "config.yaml": "key: value",
        "binary.bin": b"\x00\x01\x02\xff",
        "nested/subdir/input.txt": "nested content",
    }

    with runner.isolated_filesystem(initial_files=initial_files) as fs_path:
        # Check text file
        config_path = Path(fs_path) / "config.yaml"
        assert config_path.is_file()
        assert config_path.read_text(encoding="utf-8") == "key: value"

        # Check binary file
        bin_path = Path(fs_path) / "binary.bin"
        assert bin_path.is_file()
        assert bin_path.read_bytes() == b"\x00\x01\x02\xff"

        # Check nested file
        nested_path = Path(fs_path) / "nested" / "subdir" / "input.txt"
        assert nested_path.is_file()
        assert nested_path.read_text(encoding="utf-8") == "nested content"

        # Verify current working directory behavior
        assert Path("config.yaml").read_text(encoding="utf-8") == "key: value"


def test_initial_files_empty_mapping():
    runner = click.testing.CliRunner()

    with runner.isolated_filesystem(initial_files={}) as fs_path:
        assert list(Path(fs_path).iterdir()) == []


def test_initial_files_reject_parent_traversal(tmp_path):
    runner = click.testing.CliRunner()

    with pytest.raises(ValueError):
        with runner.isolated_filesystem(
            temp_dir=tmp_path,
            initial_files={"../escaped.txt": "unsafe"},
        ):
            pass

    assert not (tmp_path / "escaped.txt").exists()
    assert list(tmp_path.iterdir()) == []


def test_initial_files_reject_absolute_path(tmp_path):
    runner = click.testing.CliRunner()
    destination = tmp_path / "outside.txt"

    with pytest.raises(ValueError):
        with runner.isolated_filesystem(
            temp_dir=tmp_path,
            initial_files={str(destination): "unsafe"},
        ):
            pass

    assert not destination.exists()


def test_initial_files_cleanup_after_exit():
    runner = click.testing.CliRunner()
    cwd = os.getcwd()

    with runner.isolated_filesystem(
        initial_files={"hello.txt": "hello"}
    ) as fs_path:
        assert Path("hello.txt").exists()

    assert os.getcwd() == cwd
    assert not Path(fs_path).exists()


def test_initial_files_invalid_content(tmp_path):
    runner = click.testing.CliRunner()

    with pytest.raises(TypeError, match="initial_files values must be str or bytes"):
        with runner.isolated_filesystem(
            temp_dir=tmp_path,
            initial_files={"invalid.txt": 123},
        ):
            pass

    assert list(tmp_path.iterdir()) == []
