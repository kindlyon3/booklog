import type { ImageMetadata } from "astro";
import { slugify } from "./slugify";

/** A book, film, or TV season, shaped for display. */
export type Entry = {
  id: string;
  title: string;
  aside?: string;
  people: string[];
  peopleBase: PeopleBase;
  role?: string;
  cover?: ImageMetadata;
  details: (string | number)[];
  note?: string;
  rating?: number;
  finished?: string;
  inProgress: boolean;
  filter: Record<string, string>;
  pages?: number;
};

export type PeopleBase = "authors" | "directors";

export type Person = { name: string; slug: string; entries: Entry[] };

export function url(path = ""): string {
  return `${import.meta.env.BASE_URL.replace(/\/$/, "")}/${path}`;
}

/** Newest first; in-progress entries first of all. Stable, so YAML order holds within a month. */
export function byFinished(entries: Entry[]): Entry[] {
  return entries.sort((a, b) => (b.finished ?? "9999").localeCompare(a.finished ?? "9999"));
}

export function isFinished(entry: Entry): entry is Entry & { finished: string } {
  return entry.finished !== undefined;
}

export function getPeople(entries: Entry[]): Person[] {
  const credits = entries.flatMap((entry) => entry.people.map((name) => ({ name, entry })));
  return groupBy(credits, (credit) => credit.name)
    .map(([name, group]) => ({ name, slug: slugify(name), entries: group.map((c) => c.entry) }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function monthName(finished: string): string {
  const [year, month] = finished.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1)).toLocaleString("en-US", {
    month: "long",
    timeZone: "UTC",
  });
}

export function present<T>(value: T | undefined): value is T {
  return value !== undefined;
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

export function groupBy<T>(items: T[], key: (item: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const group = groups.get(key(item));
    if (group) group.push(item);
    else groups.set(key(item), [item]);
  }
  return [...groups];
}
