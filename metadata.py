"""Episode title/description from a small text file you fill in each week.

Create `sermon_info.txt` next to the script (any time before the recording
lands), e.g.:

    preacher: Pastor Rice
    text: Numbers 16 & 17
    day: 21st Sunday after Pentecost A.D. 2026
    description: optional - leave out to use the default

Title becomes:  Pastor Rice on Numbers 16 & 17 - 21st Sunday after Pentecost A.D. 2026
After a successful upload the file is moved to `used_info/`, so one week's
details can never be reused on the next week's sermon.
"""
import logging
import re
import shutil
import time
from pathlib import Path

import config

log = logging.getLogger("sermon")
INFO = config.WATCH_DIR / "sermon_info.txt"
USED = config.WATCH_DIR / "used_info"
REQUIRED = ("preacher", "text", "day")


def _long_text(text: str) -> str:
    """'Numbers 16 & 17' -> 'Numbers chapter 16 & 17'. Verse references like
    'John 3:1-17' are left alone."""
    m = re.fullmatch(r"(.+?)\s+(\d+(?:\s*(?:&|,|-|and)\s*\d+)*)", text)
    return f"{m.group(1)} chapter {m.group(2)}" if m else text


def load(path: Path = INFO) -> tuple[str, str] | None:
    """Return (title, description), or None if missing/incomplete/stale."""
    if not path.exists():
        log.warning("no %s - uploading with a fallback title", path.name)
        return None
    age_days = (time.time() - path.stat().st_mtime) / 86400
    if age_days > config.INFO_MAX_AGE_DAYS:
        log.warning("%s is %.0f days old (stale?) - ignoring it", path.name, age_days)
        return None
    fields = {}
    for line in path.read_text().splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            fields[k.strip().lower()] = v.strip()
    missing = [k for k in REQUIRED if not fields.get(k)]
    if missing:
        log.warning("%s is missing %s - uploading with a fallback title", path.name, missing)
        return None
    title = config.TITLE_TEMPLATE.format(**fields)
    desc = fields.get("description") or config.DESCRIPTION_TEMPLATE.format(
        **fields, text_long=_long_text(fields["text"]))
    return title, desc


def mark_used(path: Path = INFO) -> None:
    if path.exists():
        USED.mkdir(exist_ok=True)
        shutil.move(str(path), USED / f"{time.strftime('%Y-%m-%d')}-{path.name}")
