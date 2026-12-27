import errno
import os
import subprocess
import sys

import organizer


def make(folder, *names):
    for name in names:
        (folder / name).write_text(name)


def test_sorts_files_into_category_folders(tmp_path):
    make(tmp_path, "photo.JPG", "scan.pdf", "setup.exe", "backup.zip", "notes.txt")
    assert organizer.organize_directory(str(tmp_path)) == 4
    assert (tmp_path / "Images" / "photo.JPG").exists()
    assert (tmp_path / "Documents" / "scan.pdf").exists()
    assert (tmp_path / "Software" / "setup.exe").exists()
    assert (tmp_path / "Archives" / "backup.zip").exists()
    # Unknown types stay where they are.
    assert (tmp_path / "notes.txt").exists()


def test_name_collision_gets_a_number_suffix(tmp_path):
    (tmp_path / "Images").mkdir()
    (tmp_path / "Images" / "a.png").write_text("old")
    (tmp_path / "Images" / "a_1.png").write_text("old too")
    make(tmp_path, "a.png")
    organizer.organize_directory(str(tmp_path))
    assert (tmp_path / "Images" / "a.png").read_text() == "old"
    assert (tmp_path / "Images" / "a_1.png").read_text() == "old too"
    assert (tmp_path / "Images" / "a_2.png").read_text() == "a.png"


def test_subfolders_are_left_alone(tmp_path):
    (tmp_path / "trip.png").mkdir()
    assert organizer.organize_directory(str(tmp_path)) == 0
    assert (tmp_path / "trip.png").is_dir()


def test_main_uses_the_given_folder(tmp_path, capsys):
    make(tmp_path, "doc.docx")
    assert organizer.main([str(tmp_path)]) == 0
    assert (tmp_path / "Documents" / "doc.docx").exists()
    assert "Moved 1 files." in capsys.readouterr().out


def test_main_rejects_missing_folder(tmp_path, capsys):
    assert organizer.main([str(tmp_path / "does-not-exist")]) == 1
    assert "is not a folder" in capsys.readouterr().err


def test_file_named_like_a_category_folder_does_not_crash(tmp_path, capsys):
    (tmp_path / "Images").write_text("not a folder")
    make(tmp_path, "photo.png", "scan.pdf")
    assert organizer.organize_directory(str(tmp_path)) == 1
    assert (tmp_path / "Images").read_text() == "not a folder"
    assert (tmp_path / "photo.png").exists()
    assert (tmp_path / "Documents" / "scan.pdf").exists()
    assert "Skipping photo.png" in capsys.readouterr().out


def test_links_are_left_alone(tmp_path):
    # A relative link would no longer find its file after being moved into a subfolder.
    (tmp_path / "album").mkdir()
    make(tmp_path / "album", "real.png")
    (tmp_path / "link.png").symlink_to("album/real.png")
    assert organizer.organize_directory(str(tmp_path)) == 0
    assert (tmp_path / "link.png").read_text() == "real.png"


def test_broken_link_in_the_target_folder_is_not_replaced(tmp_path):
    (tmp_path / "Images").mkdir()
    (tmp_path / "Images" / "a.png").symlink_to("missing.png")
    make(tmp_path, "a.png")
    organizer.organize_directory(str(tmp_path))
    assert (tmp_path / "Images" / "a.png").is_symlink()
    assert (tmp_path / "Images" / "a_1.png").read_text() == "a.png"


def fail_rename_of(monkeypatch, name, error_number):
    real_rename = organizer.os.rename

    def rename(source, destination):
        if source.endswith(name):
            raise OSError(error_number, "simulated error")
        return real_rename(source, destination)

    monkeypatch.setattr(organizer.os, "rename", rename)


def test_one_file_that_cannot_be_moved_does_not_stop_the_rest(tmp_path, monkeypatch, capsys):
    make(tmp_path, "a.zip", "b.png", "c.pdf")
    fail_rename_of(monkeypatch, "b.png", errno.EACCES)
    assert organizer.organize_directory(str(tmp_path)) == 2
    assert (tmp_path / "b.png").exists()
    assert list((tmp_path / "Images").iterdir()) == []  # no second copy
    assert (tmp_path / "Archives" / "a.zip").exists()
    assert (tmp_path / "Documents" / "c.pdf").exists()
    out = capsys.readouterr().out
    assert "Could not move b.png" in out
    assert "Moved 2 files." in out


def test_file_is_copied_when_the_category_folder_is_on_another_drive(tmp_path, monkeypatch):
    make(tmp_path, "b.png")
    fail_rename_of(monkeypatch, "b.png", errno.EXDEV)
    assert organizer.organize_directory(str(tmp_path)) == 1
    assert not (tmp_path / "b.png").exists()
    assert (tmp_path / "Images" / "b.png").read_text() == "b.png"


def test_category_folder_that_cannot_be_created_is_reported(tmp_path, monkeypatch, capsys):
    make(tmp_path, "b.png")

    def makedirs(path, exist_ok=False):
        raise PermissionError(errno.EACCES, "Permission denied")

    monkeypatch.setattr(organizer.os, "makedirs", makedirs)
    assert organizer.organize_directory(str(tmp_path)) == 0
    assert (tmp_path / "b.png").exists()
    assert "Could not move b.png" in capsys.readouterr().out


def test_main_explains_a_folder_that_cannot_be_read(tmp_path, monkeypatch, capsys):
    def no_permission(path):
        raise PermissionError(errno.EACCES, "Permission denied", path)

    monkeypatch.setattr(organizer.os, "listdir", no_permission)
    assert organizer.main([str(tmp_path)]) == 1
    error = capsys.readouterr().err
    assert "could not read" in error
    assert "Permission denied" in error


def test_dry_run_shows_the_moves_but_changes_nothing(tmp_path, capsys):
    make(tmp_path, "photo.png", "notes.txt")
    assert organizer.main([str(tmp_path), "--dry-run"]) == 0
    assert sorted(entry.name for entry in tmp_path.iterdir()) == ["notes.txt", "photo.png"]
    out = capsys.readouterr().out
    assert f"photo.png -> {os.path.join('Images', 'photo.png')}" in out
    assert "notes.txt" not in out
    assert "Would move 1 files. Nothing was changed." in out


def test_dry_run_shows_the_same_names_as_the_real_run(tmp_path, monkeypatch, capsys):
    # "a.png" has to become "a_1.png", so the file already called "a_1.png" needs another name.
    (tmp_path / "Images").mkdir()
    make(tmp_path / "Images", "a.png")
    make(tmp_path, "a.png", "a_1.png")
    monkeypatch.setattr(organizer.os, "listdir", lambda path: ["Images", "a.png", "a_1.png"])
    organizer.organize_directory(str(tmp_path), dry_run=True)
    out = capsys.readouterr().out
    images = tmp_path / "Images"
    assert f"a.png -> {os.path.join('Images', 'a_1.png')}" in out
    assert f"a_1.png -> {os.path.join('Images', 'a_1_1.png')}" in out

    organizer.organize_directory(str(tmp_path))
    assert (images / "a_1.png").read_text() == "a.png"
    assert (images / "a_1_1.png").read_text() == "a_1.png"


def test_file_name_the_terminal_cannot_show_does_not_stop_the_preview(tmp_path):
    make(tmp_path, "写真.png", "scan.pdf")
    result = subprocess.run(
        [sys.executable, organizer.__file__, str(tmp_path), "--dry-run"],
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        capture_output=True,
    )
    assert result.returncode == 0
    assert b"Would move 2 files." in result.stdout
