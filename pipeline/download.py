"""Download the source file once and verify its checksum."""

import hashlib
import logging
import urllib.request
from pathlib import Path

from pipeline.config import SOURCE_FILE, SOURCE_SHA256, SOURCE_URL

log = logging.getLogger(__name__)


def sha256(path: Path) -> str:
    """Return the SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download(target: Path = SOURCE_FILE) -> Path:
    """Fetch the dataset if it is missing; refuse a file that differs from the analysed one."""
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        log.info("Downloading %s", SOURCE_URL)
        urllib.request.urlretrieve(SOURCE_URL, partial)  # noqa: S310
        partial.rename(target)
    if (actual := sha256(target)) != SOURCE_SHA256:
        raise ValueError(f"Unexpected checksum {actual} for {target}: the source has changed")
    log.info("Source is ready: %s", target)
    return target


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    download()
