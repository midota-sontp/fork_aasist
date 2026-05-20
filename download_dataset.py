"""
AASIST
Copyright (c) 2021-present NAVER Corp.
MIT license
"""

import argparse
import os
from pathlib import Path
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile


DATASET_URL = (
    "https://datashare.ed.ac.uk/bitstream/handle/10283/3336/LA.zip"
    "?sequence=3&isAllowed=y"
)
KAGGLE_DATASET = "awsaf49/asvpoof-2019-dataset"
DEFAULT_KAGGLE_CACHE = Path(".cache") / "kagglehub"


def download_file(url: str, output_path: Path) -> None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0",
        },
    )

    with urllib.request.urlopen(req, timeout=120) as resp:
        total = resp.headers.get("Content-Length")
        total_size = int(total) if total else None

        with output_path.open("wb") as f:
            downloaded = 0
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                downloaded += len(chunk)
                if total_size:
                    pct = downloaded * 100.0 / total_size
                    print(f"\rDownloading: {pct:6.2f}%", end="", flush=True)

    if total_size:
        print()


def _is_expected_la_dir(path: Path) -> bool:
    return (path / "ASVspoof2019_LA_cm_protocols").exists()


def _find_la_root(search_root: Path) -> Path:
    if _is_expected_la_dir(search_root):
        return search_root

    for candidate in search_root.rglob("ASVspoof2019_LA_cm_protocols"):
        parent = candidate.parent
        if _is_expected_la_dir(parent):
            return parent

    raise FileNotFoundError(
        "Could not find ASVspoof2019 LA structure with protocols folder."
    )


def _setup_la_target(la_root: Path) -> None:
    target = Path("LA")
    if target.exists():
        print("LA directory already exists. Skipping move/link.")
        return

    if la_root.resolve() == target.resolve():
        return

    try:
        target.symlink_to(la_root.resolve(), target_is_directory=True)
        print(f"Linked {target} -> {la_root}")
    except OSError:
        # Symlink may fail on some mounted volumes; copy as fallback.
        shutil.copytree(la_root, target)
        print(f"Copied dataset to {target}")


def download_from_datashare() -> int:
    zip_path = Path("LA.zip")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_zip = Path(tmp_dir) / "LA.zip"
        try:
            print("Downloading ASVspoof2019 LA dataset from datashare...")
            download_file(DATASET_URL, tmp_zip)
        except urllib.error.URLError as err:
            print(f"Datashare download failed: {err}")
            return 1

        if not zipfile.is_zipfile(tmp_zip):
            print("Downloaded file is not a valid ZIP from datashare.")
            return 1

        shutil.move(str(tmp_zip), str(zip_path))

    print("Extracting LA.zip...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(".")

    _setup_la_target(_find_la_root(Path(".")))
    print("Done.")
    return 0


def download_from_kagglehub() -> int:
    cache_dir = Path(os.environ.get("KAGGLEHUB_CACHE", DEFAULT_KAGGLE_CACHE))
    cache_dir.mkdir(parents=True, exist_ok=True)
    os.environ["KAGGLEHUB_CACHE"] = str(cache_dir.resolve())

    try:
        import kagglehub
    except ImportError:
        print("kagglehub is not installed. Run: pip install kagglehub")
        return 1

    print(f"Downloading dataset from KaggleHub: {KAGGLE_DATASET}")
    print(f"Using KaggleHub cache: {os.environ['KAGGLEHUB_CACHE']}")
    dataset_path = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    print(f"Downloaded to cache: {dataset_path}")

    try:
        la_root = _find_la_root(dataset_path)
    except FileNotFoundError as err:
        print(str(err))
        return 1

    _setup_la_target(la_root)
    print("Done.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        choices=["auto", "datashare", "kaggle"],
        default="auto",
        help="dataset source (default: auto)",
    )
    args = parser.parse_args()

    if args.source == "datashare":
        return download_from_datashare()
    if args.source == "kaggle":
        return download_from_kagglehub()

    rc = download_from_datashare()
    if rc == 0:
        return 0

    print("Falling back to KaggleHub...")
    return download_from_kagglehub()


if __name__ == "__main__":
    raise SystemExit(main())