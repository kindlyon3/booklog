"""Shared helpers: paths, text normalization, HTTP, and YAML/JSON storage."""

import io
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src/data"

session = requests.Session()
session.headers["User-Agent"] = "booklog/1.0 (personal reading log)"
session.mount(
    "https://",
    HTTPAdapter(max_retries=Retry(total=5, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))),
)

yaml = YAML()
yaml.indent(mapping=2, sequence=2, offset=0)
yaml.width = 4096


def fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", fold(text).replace("'", "")).split())


def names(value: str | list[str]) -> list[str]:
    return list(value) if isinstance(value, list) else [value]


def name_list(text: str) -> str | CommentedSeq:
    """'A, B' becomes a flow-style list; a single name stays a string."""
    parts = [part.strip() for part in text.split(",")]
    if len(parts) == 1:
        return parts[0]
    seq = CommentedSeq(parts)
    seq.fa.set_flow_style()
    return seq


def same_person(wanted: str, candidate: str) -> bool:
    """Surname must match; first initial too when both names have one."""
    want, have = normalize(wanted).split(), normalize(candidate).split()
    if not want or want[-1] not in have:
        return False
    return len(want) == 1 or len(have) == 1 or want[0][0] == have[0][0]


def get_json(url: str, params: dict[str, str]) -> Any:
    for attempt in range(4):
        time.sleep(1 + 5 * attempt)
        resp = session.get(url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if not (isinstance(data, dict) and "error" in data):  # MediaWiki reports errors with status 200
            return data
    raise RuntimeError(f"{url}: {data['error'].get('info', data['error'])}")


def load_list(path: Path) -> CommentedSeq:
    return yaml.load(path) or CommentedSeq()


def save_list(path: Path, items: CommentedSeq) -> None:
    out = io.StringIO()
    yaml.dump(items, out)
    spaced = re.sub(r"\n(?=- )", "\n\n", out.getvalue())
    path.write_text(re.sub(r"\n{3,}", "\n\n", spaced))


def load_meta(path: Path) -> dict[str, dict[str, Any]]:
    return json.loads(path.read_text()) if path.exists() else {}


def save_meta(path: Path, meta: dict[str, dict[str, Any]]) -> None:
    path.write_text(json.dumps(dict(sorted(meta.items())), indent=2, ensure_ascii=False) + "\n")


def insert_finished(items: CommentedSeq, item: CommentedMap) -> None:
    later = (i for i, x in enumerate(items) if x.get("finished", "9999") <= item["finished"])
    items.insert(next(later, len(items)), item)
