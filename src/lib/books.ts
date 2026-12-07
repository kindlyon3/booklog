import type { ImageMetadata } from "astro";
import { getCollection } from "astro:content";
import meta from "../data/meta.json";
import { byFinished, present, type Entry } from "./log";

type Fetched = { pages?: number; published?: number };

const covers = import.meta.glob<{ default: ImageMetadata }>("../assets/covers/*.jpg", {
  eager: true,
});
const roles = { editor: ", ed.", translator: ", trans." };

export async function getBooks(): Promise<Entry[]> {
  const books = await getCollection("books");
  return byFinished(
    books.map(({ id, data: book }) => {
      const fetched: Fetched = (meta as Record<string, Fetched>)[id] ?? {};
      const pages = book.pages ?? fetched.pages;
      return {
        id,
        title: book.title,
        aside: book.edition && `(${book.edition})`,
        people: [book.author].flat(),
        peopleBase: "authors",
        role: book.role && roles[book.role],
        cover: covers[`../assets/covers/${id}.jpg`]?.default,
        details: [book.published ?? fetched.published, pages && `${pages} pp`, book.form].filter(
          present,
        ),
        note: book.note,
        rating: book.rating,
        finished: book.finished,
        inProgress: book.status === "reading",
        filter: { form: book.form },
        pages,
      };
    }),
  );
}

export function totalPages(entries: Entry[]): number {
  return entries.reduce((sum, entry) => sum + (entry.pages ?? 0), 0);
}
