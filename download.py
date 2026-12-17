"""Fetch the pinned public Olist export. Never silently accept a changed snapshot."""

from pathlib import Path
import hashlib, subprocess, zipfile

root = Path("data/raw")
root.mkdir(parents=True, exist_ok=True)
archive = root / "olist.zip"
if not archive.exists():
    subprocess.run(
        [
            "curl",
            "-fL",
            "--retry",
            "3",
            "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce",
            "-o",
            str(archive),
        ],
        check=True,
    )
if (
    hashlib.sha256(archive.read_bytes()).hexdigest()
    != "967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784"
):
    raise ValueError(
        "Unexpected archive. Check publisher version and license before rebuilding."
    )
with zipfile.ZipFile(archive) as z:
    z.extractall(root)
