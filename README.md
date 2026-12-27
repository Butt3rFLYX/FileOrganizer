# File Organizer

[![tests](https://github.com/Butt3rFLYX/FileOrganizer/actions/workflows/tests.yml/badge.svg)](https://github.com/Butt3rFLYX/FileOrganizer/actions/workflows/tests.yml)

This repository contains a Python script that organizes files in a given directory by their extension categories. The script scans the chosen folder and moves files into subfolders named after categories such as images (.jpg, .jpeg, .png), documents (.pdf, .docx, .doc), software (.exe, .msi) and archives (.zip). If a file with the same name exists in the target folder, the script renames the incoming file by adding a number suffix.

To run the script, pass the folder you want to tidy as an argument:

```
python organizer.py ~/Downloads
```

To see first what would happen, add `--dry-run`. The script then only lists the files with their new places and changes nothing:

```
python organizer.py ~/Downloads --dry-run
```

If names differ only in upper and lower case (`A.png` and `a.png`), the number suffix in the real run can be different from the preview.

Without `--dry-run`, the script will create the necessary subfolders and move the files accordingly. Files with other extensions, links (symlinks) and subfolders are left where they are. When it finishes, it prints a summary of how many files were moved.

## Running the tests

```
python -m pip install pytest
python -m pytest
```
