
from pathlib import Path
from zipfile import ZipFile
import shutil


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "Data"
WORKING_DIR = PROJECT_ROOT / "Working_Data"

SUBJECT = "subject36"
ARCHIVE = DATA_DIR / "DATASET_2.zip_01.zip"

FILES = ["vid.avi", "ground_truth.txt"]


def extract_subject():
    if not ARCHIVE.is_file():
        raise FileNotFoundError(f"Archive not found: {ARCHIVE}")

    output_dir = WORKING_DIR / "DATASET_2" / SUBJECT

    with ZipFile(ARCHIVE, "r") as archive:
        members = [f"DATASET_2/{SUBJECT}/{name}" for name in FILES]

        for member in members:
            if member not in archive.namelist():
                raise FileNotFoundError(f"Missing archive member: {member}")

        output_dir.mkdir(parents=True, exist_ok=True)

        for name, member in zip(FILES, members):
            destination = output_dir / name

            if destination.exists():
                print(f"Skipped existing file: {destination}")
                continue

            print(f"Extracting: {member}")

            with archive.open(member) as source:
                with destination.open("xb") as target:
                    shutil.copyfileobj(source, target)

            print(f"Saved: {destination}")
            print(f"Size: {destination.stat().st_size:,} bytes")

    print("\nExtraction completed.")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    extract_subject()
