import { defineCollection } from "astro:content";
import { file } from "astro/loaders";
import { z } from "astro/zod";
import { parse } from "yaml";
import { slugify } from "./lib/slugify";

export const FORMS = ["fiction", "nonfiction", "poetry", "religion"] as const;
export const KINDS = ["film", "series"] as const;

const names = z.union([z.string(), z.array(z.string()).nonempty()]);
const count = z.number().int().positive();
const finished = z
  .string()
  .regex(/^\d{4}-(0[1-9]|1[0-2])$/, "use YYYY-MM")
  .optional();
const rating = z.number().min(0.5).max(5).multipleOf(0.5).optional();

function load<T extends { title: string }>(path: string, id: (item: T) => string) {
  return file(path, {
    parser: (text) => ((parse(text) ?? []) as T[]).map((item) => ({ id: id(item), ...item })),
  });
}

const books = defineCollection({
  loader: load<{ title: string }>("src/data/books.yaml", (book) => slugify(book.title)),
  schema: z
    .object({
      title: z.string(),
      author: names,
      role: z.enum(["editor", "translator"]).optional(),
      edition: z.string().optional(),
      form: z.enum(FORMS),
      status: z.enum(["reading", "read"]).default("read"),
      finished,
      rating,
      pages: count.optional(),
      published: z.number().int().optional(),
      olid: z.string().optional(),
      note: z.string().optional(),
    })
    .refine((book) => book.status === "reading" || book.finished, {
      message: "finished (YYYY-MM) is required unless status is reading",
    }),
});

// Must match watch_id() in scripts/wikidata.py.
function watchId(item: { title: string; season?: number }): string {
  return slugify(item.season ? `${item.title} season ${item.season}` : item.title);
}

const watched = defineCollection({
  loader: load("src/data/watched.yaml", watchId),
  schema: z
    .object({
      title: z.string(),
      kind: z.enum(KINDS),
      season: count.optional(),
      director: names.optional(),
      status: z.enum(["watching", "watched"]).default("watched"),
      finished,
      rating,
      year: z.number().int().optional(),
      runtime: count.optional(),
      episodes: count.optional(),
      wikidata: z.string().optional(),
      note: z.string().optional(),
    })
    .refine((item) => item.status === "watching" || item.finished, {
      message: "finished (YYYY-MM) is required unless status is watching",
    })
    .refine((item) => (item.kind === "series") === (item.season !== undefined), {
      message: "season is required for a series and not allowed for a film",
    }),
});

export const collections = { books, watched };
