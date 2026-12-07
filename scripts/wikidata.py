"""Film and TV season metadata from Wikidata."""

import math
from difflib import SequenceMatcher
from typing import Any

from common import get_json, names, normalize, same_person, slugify

API_URL = "https://www.wikidata.org/w/api.php"
SPARQL_URL = "https://query.wikidata.org/sparql"
FILM, SERIES = "Q11424", "Q5398426"
PEOPLE = {FILM: "P57", SERIES: "P170"}  # director, creator

WORKS = """
SELECT ?item ?links (MIN(YEAR(?date)) AS ?year) (SAMPLE(?minutes) AS ?runtime)
       (GROUP_CONCAT(DISTINCT ?name; separator="|") AS ?people) WHERE {
  VALUES ?item { %(ids)s }
  ?item wdt:P31/wdt:P279* wd:%(cls)s; wikibase:sitelinks ?links.
  OPTIONAL { ?item wdt:P577 ?date }
  OPTIONAL { ?item p:P2047/psv:P2047 [ wikibase:quantityAmount ?minutes; wikibase:quantityUnit wd:Q7727 ] }
  OPTIONAL { ?item wdt:%(people)s ?person. ?person rdfs:label ?name FILTER(LANG(?name) IN ("en", "mul")) }
}
GROUP BY ?item ?links
"""

SEASON = """
SELECT ?season (MIN(YEAR(?date)) AS ?year) (SAMPLE(?count) AS ?episodes) WHERE {
  VALUES ?type { wd:Q3464665 wd:Q70990126 }
  ?season wdt:P31/wdt:P279* ?type; (p:P179|p:P361) ?part.
  ?part (ps:P179|ps:P361) wd:%(series)s; pq:P1545 "%(number)s".
  OPTIONAL { ?season wdt:P577|wdt:P580 ?date }
  OPTIONAL { ?season wdt:P1113 ?count }
}
GROUP BY ?season
"""


def watch_id(item: dict[str, Any]) -> str:
    season = item.get("season")
    return slugify(f"{item['title']} season {season}" if season else item["title"])


def sparql(query: str) -> list[dict[str, str]]:
    rows = get_json(SPARQL_URL, {"query": query, "format": "json"})["results"]["bindings"]
    return [{key: value["value"] for key, value in row.items()} for row in rows]


def candidates(title: str, cls: str) -> list[str]:
    """Label matches, plus full-text matches that are directly a film or series."""
    params = {"action": "wbsearchentities", "search": title, "language": "en", "type": "item"}
    hits = get_json(API_URL, {**params, "limit": "20", "format": "json"})["search"]
    params = {"action": "query", "list": "search", "srsearch": f"{title} haswbstatement:P31={cls}"}
    found = get_json(API_URL, {**params, "srlimit": "50", "format": "json"})
    pages = found.get("query", {}).get("search", [])  # full-text search is sometimes busy
    return list(dict.fromkeys([hit["id"] for hit in hits] + [page["title"] for page in pages]))


def titles(ids: list[str]) -> dict[str, list[str]]:
    """Label and aliases for each item, in English or the language-neutral "mul"."""
    found = {}
    for start in range(0, len(ids), 50):
        params = {"action": "wbgetentities", "ids": "|".join(ids[start : start + 50]), "format": "json"}
        entities = get_json(API_URL, {**params, "props": "labels|aliases", "languages": "en|mul"})["entities"]
        for key, entity in entities.items():
            labels, aliases = entity.get("labels", {}), entity.get("aliases", {})
            label = (labels.get("en") or labels.get("mul") or {}).get("value")
            extra = [a["value"] for lang in ("en", "mul") for a in aliases.get(lang, [])]
            found[key] = ([label] if label else []) + extra
    return found


def works(ids: list[str], cls: str) -> list[dict[str, Any]]:
    if not ids:
        return []
    rows = sparql(WORKS % {"ids": " ".join(f"wd:{i}" for i in ids), "cls": cls, "people": PEOPLE[cls]})
    found = titles([row["item"].rsplit("/", 1)[1] for row in rows]) if rows else {}
    return [
        {
            "id": (key := row["item"].rsplit("/", 1)[1]),
            "titles": found.get(key) or [key],
            "links": int(row["links"]),
            "year": int(row["year"]) if row.get("year") else None,
            "runtime": round(float(row["runtime"])) if row.get("runtime") else None,
            "people": sorted(set(filter(None, row.get("people", "").split("|")))),
        }
        for row in rows
    ]


def person_matches(work: dict[str, Any], wanted: list[str]) -> bool:
    return any(same_person(w, p) for w in wanted for p in work["people"])


def similarity(work: dict[str, Any], title: str) -> float:
    return max(SequenceMatcher(None, normalize(title), normalize(t)).ratio() for t in work["titles"])


def score(work: dict[str, Any], item: dict[str, Any]) -> float:
    total = similarity(work, item["title"])
    total += min(math.log10(work["links"] + 1), 2) / 4
    if wanted := item.get("director"):
        total += 1 if person_matches(work, names(wanted)) else 0
    if (year := item.get("year")) and work["year"]:
        total += 1 if abs(year - work["year"]) <= 1 else -1
    return total


def find(item: dict[str, Any]) -> tuple[dict[str, Any] | None, bool]:
    cls = SERIES if item["kind"] == "series" else FILM
    pinned = item.get("wikidata")
    found = works([pinned] if pinned else candidates(item["title"], cls), cls)
    if not found:
        return None, False
    best = max(found, key=lambda work: score(work, item))
    confident = bool(pinned) or similarity(best, item["title"]) == 1
    if (wanted := item.get("director")) and best["people"]:
        confident = confident and person_matches(best, names(wanted))
    return best, confident


def season(series: str, number: int) -> dict[str, Any] | None:
    rows = sparql(SEASON % {"series": series, "number": number})
    if not rows:
        return None
    row = rows[0]
    return {
        "id": row["season"].rsplit("/", 1)[1],
        "year": int(row["year"]) if row.get("year") else None,
        "episodes": int(float(row["episodes"])) if row.get("episodes") else None,
    }


def lookup(item: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Return the metadata entry for a film or season and a one-line report."""
    work, confident = find(item)
    name = item["title"] + (f", season {item['season']}" if item.get("season") else "")
    if work is None:
        return {}, f"  NOT FOUND  {name}"
    entry: dict[str, Any] = {"wikidata": work["id"]}
    if work["people"]:
        entry["people"] = work["people"]
    matched = work["titles"][0]
    if item["kind"] == "film":
        entry |= {k: work[k] for k in ("year", "runtime") if work[k]}
    elif part := season(work["id"], item["season"]):
        entry |= {"wikidata": part["id"]} | {k: part[k] for k in ("year", "episodes") if part[k]}
        matched += f", season {item['season']}"
    else:
        confident = False
        matched += " (season not found)"
    entry["matched"] = " / ".join(filter(None, [matched, ", ".join(work["people"][:2])]))

    wanted = ("year", "runtime") if item["kind"] == "film" else ("year", "episodes")
    wanted += () if item.get("director") else ("people",)
    missing = [k for k in wanted if k not in entry]
    gaps = f"  missing: {', '.join(missing)}" if missing else ""
    flag = "ok " if confident else "CHECK"
    return entry, f"  {flag:5} {name}  ->  {entry['matched']}{gaps}"
