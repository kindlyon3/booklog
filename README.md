# booklog

A month-by-month log of books read, and films and TV watched, built with [Astro](https://astro.build) and published to GitHub Pages. Book details and covers come from [Open Library](https://openlibrary.org); film and TV details come from [Wikidata](https://www.wikidata.org).

## Setup

```sh
npm install
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Adding books

Books live in [`src/data/books.yaml`](src/data/books.yaml). The `booklog` command edits it and fetches page counts, publication years, and covers.

```sh
./booklog add "Gilead" "Marilynne Robinson" fiction 4.5   # finished this month
./booklog add "Gilead" "Marilynne Robinson" fiction --reading
./booklog finish "Gilead" 4                               # reading → finished
./booklog add "Hamlet" "William Shakespeare" fiction 4 --edition Folger --month 2025-04 --note "Read aloud."
```

Forms: `fiction`, `nonfiction`, `poetry`, `religion`. Separate several authors with commas. Ratings run 0.5–5 in half steps and are optional.

## Adding films and TV

Films and TV seasons live in [`src/data/watched.yaml`](src/data/watched.yaml). A series is logged one season at a time.

```sh
./booklog watch "Perfect Days" film 4.5                   # finished this month
./booklog watch "Severance" series --season 2 --watching
./booklog finish "Severance" 4.5                          # watching → finished
./booklog watch "Heat" film 4 --year 1995 --month 2026-09 # year or --director helps with common titles
```

`finish` works for books and films alike; add `--season` if several seasons of a show are in progress.

Editing either YAML file by hand works too; run `./booklog enrich` afterwards to fetch details for new entries.

## From a phone

Open a new issue with the **Book** or **Watched** template, using the title as the issue title. Choosing **Finished** for something being read or watched marks it finished; anything else is added. A workflow applies it, fetches details, commits, redeploys, and closes the issue with what it matched. If something is wrong it comments with the error; edit the issue to retry. Only issues opened by the repository owner are applied.

Pull before editing locally, since these commits happen on GitHub.

## Fields

```yaml
- title: "Contemporary Catholic Poetry: An Anthology" # quote titles containing ": "
  author: [April Lindner, Ryan Wilson] # string, or list for several
  role: editor # optional: editor | translator
  edition: Folger # optional, shown after the title
  form: poetry
  status: reading # only while reading; omit once finished
  finished: 2026-03 # YYYY-MM
  rating: 4.5 # optional
  note: A short thought. # optional
  pages: 206 # optional override
  published: 2008 # optional override
  olid: OL2625412W # optional: pin the exact Open Library work
```

```yaml
- title: Severance
  kind: series # film | series
  season: 2 # required for a series
  director: Dan Erickson # optional override: director, or creator of a series
  status: watching # only while watching; omit once finished
  finished: 2026-12
  rating: 4.5
  note: A short thought.
  year: 2025 # optional override
  runtime: 123 # optional override, minutes (films)
  episodes: 10 # optional override (series)
  wikidata: Q101096725 # optional: pin the film, or the show for a series
```

## Fixing details

- **Wrong pages, year, runtime, or episodes:** set the field on the entry.
- **Missing director or creator:** set `director`.
- **Wrong book matched:** find the work on openlibrary.org, set `olid`, then run `./booklog enrich --only "Title"`.
- **Wrong film or show matched:** find it on wikidata.org, set `wikidata` to its Q-number, then run `./booklog enrich --only "Title"`.
- **Covers and posters:** add or replace `src/assets/covers/<slug>.jpg` for a book, or `src/assets/posters/<slug>.jpg` for a film or season. The slug is the lowercased, hyphenated title, with the season for TV (`the-wax-child.jpg`, `severance-season-2.jpg`). It must be a real JPEG, not another format renamed to `.jpg`; convert with `magick in.webp out.jpg`. Book covers are downloaded when available and never overwritten; delete one to fetch it again. Posters aren't available from an open source, so they're always added by hand.

Fetched data lives in `src/data/meta.json` and `src/data/watched-meta.json`; don't edit them by hand.

## Development

```sh
npm run dev       # local server at http://localhost:4321/booklog/
npm run build     # production build in dist/
npm run preview   # serve the build
npm run lint      # ESLint + Prettier check
npm run format    # fix formatting and lint issues
npm run check     # type check
.venv/bin/ruff check scripts && .venv/bin/ruff format scripts
```

Pushing to `main` lints, type-checks, builds, and deploys via GitHub Actions.

See [DESIGN.md](DESIGN.md) for colors, type, and components.
