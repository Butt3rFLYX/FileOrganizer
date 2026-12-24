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
