"""Add, finish, and enrich books, films, and TV seasons."""

import argparse
import re
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import openlibrary
import wikidata
from common import (
    DATA,
    insert_finished,
    load_list,
    load_meta,
    name_list,
    save_list,
    save_meta,
    slugify,
)
from ruamel.yaml.comments import CommentedMap, CommentedSeq

BOOKS, BOOKS_META = DATA / "books.yaml", DATA / "meta.json"
WATCHED, WATCHED_META = DATA / "watched.yaml", DATA / "watched-meta.json"
FORMS = ("fiction", "nonfiction", "poetry", "religion")
KINDS = ("film", "series")

Lookup = Callable[[dict[str, Any]], tuple[dict[str, Any], str]]
LISTS: tuple[tuple[Path, Path, Callable[[dict[str, Any]], str], Lookup], ...] = (
    (BOOKS, BOOKS_META, lambda book: slugify(book["title"]), openlibrary.lookup),
    (WATCHED, WATCHED_META, wikidata.watch_id, wikidata.lookup),
)


def enrich(force: bool = False, only: str | None = None) -> None:
    """Fetch details for entries without them, every entry with force, or one title with only."""
    for path, meta_path, key, lookup in LISTS:
        items = load_list(path)
        keys = {key(item) for item in items}
        meta = {k: v for k, v in load_meta(meta_path).items() if k in keys}
        for item in items:
            if only and slugify(item["title"]) != slugify(only):
                continue
            if key(item) in meta and not force and not only:
                continue
            meta[key(item)], report = lookup(item)
            print(report, flush=True)
            save_meta(meta_path, meta)
        save_meta(meta_path, meta)


def place(items: CommentedSeq, item: CommentedMap, args: argparse.Namespace, active: str | None) -> None:
    """Put a new entry at the top if in progress, otherwise in month order."""
    if active:
        if args.rating is not None or args.month:
            sys.exit(f"An entry still {active} has no rating or month yet; set them with finish")
        item["status"] = active
        items.insert(0, item)
    else:
        item["finished"] = args.month or date.today().strftime("%Y-%m")
        if args.rating is not None:
            item["rating"] = args.rating
        insert_finished(items, item)
    if args.note:
        item["note"] = args.note


def add(args: argparse.Namespace) -> None:
    books = load_list(BOOKS)
    if any(slugify(b["title"]) == slugify(args.title) for b in books):
        sys.exit(f"{args.title!r} is already in the booklog")
    book = CommentedMap(title=args.title)
    book["author"] = name_list(args.author)
    if args.edition:
        book["edition"] = args.edition
    book["form"] = args.form
    place(books, book, args, "reading" if args.reading else None)
    save_list(BOOKS, books)
    print(f"Added {args.title}")
    enrich()


def watch(args: argparse.Namespace) -> None:
    if (args.kind == "series") != (args.season is not None):
        sys.exit("A series needs --season; a film has none")
    item = CommentedMap(title=args.title)
    item["kind"] = args.kind
    if args.season is not None:
        item["season"] = args.season
    if args.director:
        item["director"] = name_list(args.director)
    if args.year:
        item["year"] = args.year
    name = args.title + (f", season {args.season}" if args.season else "")
    watched = load_list(WATCHED)
    if any(wikidata.watch_id(w) == wikidata.watch_id(item) for w in watched):
        sys.exit(f"{name!r} is already in the booklog")
    place(watched, item, args, "watching" if args.watching else None)
    save_list(WATCHED, watched)
    print(f"Added {name}")
    enrich()


def finish(args: argparse.Namespace) -> None:
    found = []
    for path, active in ((BOOKS, "reading"), (WATCHED, "watching")):
        items = load_list(path)
        for item in items:
            same = slugify(item["title"]) == slugify(args.title) and args.season in (None, item.get("season"))
            if same and item.get("status") == active:
                found.append((path, items, item))
    if not found:
        sys.exit(f"Nothing being read or watched is titled {args.title!r}")
    if len(found) > 1:
        sys.exit(f"Several entries titled {args.title!r} are in progress; add --season")
    path, items, item = found[0]
    items.remove(item)
    del item["status"]
    item["finished"] = args.month or date.today().strftime("%Y-%m")
    if args.rating is not None:
        item["rating"] = args.rating
    if "note" in item:
        item["note"] = item.pop("note")
    insert_finished(items, item)
    save_list(path, items)
    print(f"Finished {args.title}")


def rating(value: str) -> float | int:
    number = float(value)
    if not (0.5 <= number <= 5 and (number * 2).is_integer()):
        raise argparse.ArgumentTypeError("rating must be 0.5-5 in half steps")
    return int(number) if number.is_integer() else number


def month(value: str) -> str:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value):
        raise argparse.ArgumentTypeError("month must be YYYY-MM")
    return value


def positive(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("must be a positive whole number")
    return int(value)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="booklog")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="add a finished or in-progress book")
    p_add.add_argument("title")
    p_add.add_argument("author", help="separate several with commas")
    p_add.add_argument("form", choices=FORMS)
    p_add.add_argument("rating", nargs="?", type=rating)
    p_add.add_argument("--reading", action="store_true", help="mark as currently reading")
    p_add.add_argument("--edition")
    p_add.add_argument("--month", type=month, help="YYYY-MM, defaults to this month")
    p_add.add_argument("--note")
    p_add.set_defaults(func=add)

    p_watch = sub.add_parser("watch", help="add a finished or in-progress film or TV season")
    p_watch.add_argument("title")
    p_watch.add_argument("kind", choices=KINDS)
    p_watch.add_argument("rating", nargs="?", type=rating)
    p_watch.add_argument("--season", type=positive, help="required for a series")
    p_watch.add_argument("--watching", action="store_true", help="mark as currently watching")
    p_watch.add_argument("--month", type=month, help="YYYY-MM, defaults to this month")
    p_watch.add_argument("--director", help="director, or creator of a series; helps find the right one")
    p_watch.add_argument("--year", type=positive, help="release year; helps find the right one")
    p_watch.add_argument("--note")
    p_watch.set_defaults(func=watch)

    p_finish = sub.add_parser("finish", help="mark a book, film, or season in progress as finished")
    p_finish.add_argument("title")
    p_finish.add_argument("rating", nargs="?", type=rating)
    p_finish.add_argument("--season", type=positive)
    p_finish.add_argument("--month", type=month, help="YYYY-MM, defaults to this month")
    p_finish.set_defaults(func=finish)

    p_enrich = sub.add_parser("enrich", help="fetch details for entries missing them")
    p_enrich.add_argument("--force", action="store_true", help="refetch every entry")
    p_enrich.add_argument("--only", metavar="TITLE", help="refetch one title")
    p_enrich.set_defaults(func=lambda a: enrich(a.force, a.only))

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
