import argparse
import errno
import os
import shutil
import sys


def move_file(source, destination):
    """Move a file by renaming it, so a failed move never leaves a second copy behind."""
    try:
        os.rename(source, destination)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        # The category folder is a link to another drive: the file has to be copied.
        shutil.move(source, destination)


def organize_directory(directory_path, dry_run=False):
    """
    This function organizes files in a specified directory by their extensions.  
    It creates subfolders for different categories and moves files accordingly.  
    With dry_run=True nothing is changed, it only prints what would be moved.  
    Returns the number of moved files, or None if the directory cannot be read.  
    """

    # Mapping of categories to their associated file extensions
    extension_mapping = {
        'Images': ['.jpg', '.jpeg', '.png'],
        'Documents': ['.pdf', '.docx', '.doc'],
        'Software': ['.exe', '.msi'],
        'Archives': ['.zip']
    }

    try:
        entry_names = os.listdir(directory_path)
    except OSError as error:
        # For example no permission to look into the folder.
        print(f"Error: could not read {directory_path}: {error.strerror}", file=sys.stderr)
        return None

    # Counter for the number of files moved
    moved_files_count = 0

    # New places already given to a file. In a dry run the files are not really
    # there yet, so two files could otherwise be shown with the same new name.
    used_destinations = set()

    # Iterate through all entries in the directory
    for entry_name in entry_names:
        entry_path = os.path.join(directory_path, entry_name)

        # Process only real files. Links stay where they are: a relative link
        # would no longer find its file after being moved.
        if os.path.isfile(entry_path) and not os.path.islink(entry_path):
            # Extract the file extension and convert to lowercase
            _, extension = os.path.splitext(entry_name)
            extension = extension.lower()

            # Determine the target folder based on the extension
            target_folder = None
            for folder_name, extensions in extension_mapping.items():
                if extension in extensions:
                    target_folder = folder_name
                    break

            # If a target folder is found, proceed to move the file
            if target_folder:
                target_directory = os.path.join(directory_path, target_folder)
                if os.path.lexists(target_directory) and not os.path.isdir(target_directory):
                    # A file with the same name as the category folder is in the way.
                    print(f"Skipping {entry_name}: '{target_folder}' exists but is not a folder.")
                    continue
                if not dry_run:
                    try:
                        os.makedirs(target_directory, exist_ok=True)
                    except OSError as error:
                        print(f"Could not move {entry_name}: {error}")
                        continue

                # Prepare destination path and handle name collisions
                destination_path = os.path.join(target_directory, entry_name)
                base_name, ext = os.path.splitext(entry_name)
                suffix = 1
                # lexists also sees broken links
                while os.path.lexists(destination_path) or destination_path in used_destinations:
                    new_name = f"{base_name}_{suffix}{ext}"
                    destination_path = os.path.join(target_directory, new_name)
                    suffix += 1

                if dry_run:
                    used_destinations.add(destination_path)
                    new_place = os.path.join(target_folder, os.path.basename(destination_path))
                    print(f"{entry_name} -> {new_place}")
                    moved_files_count += 1
                    continue

                # Move the file and update the counter
                try:
                    move_file(entry_path, destination_path)
                except OSError as error:
                    # For example no permission, or the file is open in another program.
                    print(f"Could not move {entry_name}: {error}")
                    continue
                moved_files_count += 1

    # Print summary of moved files
    if dry_run:
        print(f"Would move {moved_files_count} files. Nothing was changed.")
    else:
        print(f"Moved {moved_files_count} files.")
    return moved_files_count


def main(argv=None):
    parser = argparse.ArgumentParser(description="Sort the files in a folder into subfolders by file type.")
    parser.add_argument("directory", help="the folder to organize, for example ~/Downloads")
    parser.add_argument("--dry-run", action="store_true", help="only show what would be moved, change nothing")
    args = parser.parse_args(argv)

    path = os.path.expanduser(args.directory)
    if not os.path.isdir(path):
        print(f"Error: {path} is not a folder.", file=sys.stderr)
        return 1
    if organize_directory(path, dry_run=args.dry_run) is None:
        return 1
    return 0


if __name__ == "__main__":
    # A file name with characters the terminal cannot show must not stop the program.
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
