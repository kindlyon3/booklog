"""Book metadata and covers from Open Library."""

import math
import re
import statistics
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from common import ROOT, get_json, names, normalize, same_person, session, slugify

COVERS = ROOT / "src/assets/covers"
SEARCH_URL = "https://openlibrary.org/search.json"
COVER_URL = "https://covers.openlibrary.org/b/id/{}-L.jpg?default=false"
FIELDS = "key,title,author_name,author_alternative_name,first_publish_year,edition_count,cover_i"
HONORIFICS = re.compile(r"^(saint|st\.|pope|brother|sister)\s+", re.IGNORECASE)


def search(**params: str) -> list[dict[str, Any]]:
    return get_json(SEARCH_URL, {**params, "fields": FIELDS, "limit": "10"}).get("docs", [])


def author_name(book: dict[str, Any]) -> str:
    return normalize(HONORIFICS.sub("", names(book["author"])[0]))


def author_matches(doc: dict[str, Any], name: str) -> bool:
    candidates = doc.get("author_name", []) + doc.get("author_alternative_name", [])
    return any(same_person(name, n) for n in candidates)


def score(doc: dict[str, Any], title: str, name: str) -> float:
    title_score = SequenceMatcher(None, normalize(title), normalize(doc.get("title", ""))).ratio()
    popularity = min(math.log10(doc.get("edition_count", 0) + 1), 2) / 4
    return (1 if author_matches(doc, name) else 0) + title_score + popularity


def find(book: dict[str, Any]) -> tuple[dict[str, Any] | None, bool]:
    if olid := book.get("olid"):
        docs = search(q=f"key:/works/{olid}")
        return (docs[0], True) if docs else (None, False)
    title = book["title"].split(":")[0]
    name = author_name(book)
    by_author = search(q=f"{normalize(title)} {name}") or search(q=f"{normalize(title)} {name.split()[-1]}")
    docs = by_author + search(title=title)
    if not docs:
        return None, False
    best = max(docs, key=lambda d: score(d, title, name))
    return best, author_matches(best, name)


def english_editions(work_key: str) -> list[dict[str, Any]]:
    entries = get_json(f"https://openlibrary.org{work_key}/editions.json", {"limit": "100"})["entries"]
    english = [e for e in entries if {"key": "/languages/eng"} in e.get("languages", [])]
    return english or entries


def download_cover(cover_id: int, path: Path) -> None:
    resp = session.get(COVER_URL.format(cover_id), timeout=60)
    if resp.status_code == 200:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(resp.content)


def lookup(book: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Return the metadata entry for a book and a one-line report."""
    doc, confident = find(book)
    if doc is None:
        return {}, f"  NOT FOUND  {book['title']}"
    entry: dict[str, Any] = {
        "olid": doc["key"].removeprefix("/works/"),
        "matched": f"{doc.get('title')} / {', '.join(doc.get('author_name', [])[:2])}",
    }
    editions = english_editions(doc["key"])
    page_counts = [e["number_of_pages"] for e in editions if e.get("number_of_pages")]
    if page_counts:
        entry["pages"] = int(statistics.median(page_counts))
    if published := doc.get("first_publish_year"):
        entry["published"] = published

    cover = COVERS / f"{slugify(book['title'])}.jpg"
    cover_ids = [c for e in editions for c in e.get("covers") or [] if c and c > 0]
    if doc.get("cover_i"):
        cover_ids.append(doc["cover_i"])
    if cover_ids and not cover.exists():
        download_cover(cover_ids[0], cover)

    flag = "ok " if confident else "CHECK"
    missing = [k for k in ("pages", "published") if k not in entry] + ([] if cover.exists() else ["cover"])
    gaps = f"  missing: {', '.join(missing)}" if missing else ""
    return entry, f"  {flag:5} {book['title']}  ->  {entry['matched']}{gaps}"
