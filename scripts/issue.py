"""Apply a Book or Watched issue form."""

import os
import re

import booklog
from common import load_list, slugify


def fields(body: str) -> dict[str, str]:
    parts = re.split(r"^### (.+)$", body, flags=re.MULTILINE)[1:]
    values = {label.strip(): value.strip() for label, value in zip(parts[::2], parts[1::2], strict=True)}
    return {label: "" if value in ("_No response_", "None") else value for label, value in values.items()}


def in_progress(form: dict[str, str]) -> bool:
    """Whether the title is being read or watched, so Finished means finish it."""
    path, active = (booklog.WATCHED, "watching") if "Type" in form else (booklog.BOOKS, "reading")
    season = form.get("Season")
    return any(
        item.get("status") == active
        and slugify(item["title"]) == slugify(form["Title"])
        and (not season or str(item.get("season")) == season)
        for item in load_list(path)
    )


def command(form: dict[str, str]) -> list[str]:
    title, status = form["Title"], form["Status"]
    if status == "Finished" and in_progress(form):
        argv = ["finish", title]
        if form.get("Season"):
            argv.append(f"--season={form['Season']}")
    elif "Type" in form:
        argv = ["watch", title, form["Type"]]
        options = {"--season": "Season", "--director": "Director", "--year": "Year", "--note": "Note"}
        argv += [f"{flag}={form[label]}" for flag, label in options.items() if form.get(label)]
        if status == "Watching":
            argv.append("--watching")
    else:
        argv = ["add", title, form["Author"], form["Form"]]
        options = {"--edition": "Edition", "--note": "Note"}
        argv += [f"{flag}={form[label]}" for flag, label in options.items() if form.get(label)]
        if status == "Reading":
            argv.append("--reading")
    if form.get("Rating"):
        argv.append(form["Rating"])
    if form.get("Month finished"):
        argv.append(f"--month={form['Month finished']}")
    return argv


def message(argv: list[str], form: dict[str, str]) -> str:
    name = argv[1] + (f", season {form['Season']}" if form.get("Season") else "")
    if argv[0] == "finish":
        return f"Finish {name}"
    if "--reading" in argv or "--watching" in argv:
        return f"Start {name}"
    return f"Add {name}"


if __name__ == "__main__":
    form = fields(os.environ["ISSUE_BODY"]) | {"Title": os.environ["ISSUE_TITLE"].strip()}
    argv = command(form)
    booklog.main(argv)
    with open(os.environ["MESSAGE_FILE"], "w") as f:
        f.write(message(argv, form) + "\n")
