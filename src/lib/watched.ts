import type { ImageMetadata } from "astro";
import { getCollection } from "astro:content";
import meta from "../data/watched-meta.json";
import { byFinished, plural, present, type Entry } from "./log";

type Fetched = { year?: number; runtime?: number; episodes?: number; people?: string[] };

const posters = import.meta.glob<{ default: ImageMetadata }>("../assets/posters/*.jpg", {
  eager: true,
});

export async function getWatched(): Promise<Entry[]> {
  const watched = await getCollection("watched");
  return byFinished(
    watched.map(({ id, data: item }) => {
      const fetched: Fetched = (meta as Record<string, Fetched>)[id] ?? {};
      const runtime = item.runtime ?? fetched.runtime;
      const episodes = item.episodes ?? fetched.episodes;
      const length =
        item.kind === "film"
          ? runtime && `${runtime} min`
          : episodes && plural(episodes, "episode");
      return {
        id,
        title: item.title,
        aside: item.season ? `Season ${item.season}` : undefined,
        people: item.director ? [item.director].flat() : (fetched.people ?? []),
        peopleBase: "directors",
        cover: posters[`../assets/posters/${id}.jpg`]?.default,
        details: [item.year ?? fetched.year, length, item.kind].filter(present),
        note: item.note,
        rating: item.rating,
        finished: item.finished,
        inProgress: item.status === "watching",
        filter: { type: item.kind },
      };
    }),
  );
}

export function summary(entries: Entry[]): string {
  const films = entries.filter((entry) => entry.filter.type === "film").length;
  const parts = [
    films && plural(films, "film"),
    entries.length - films && plural(entries.length - films, "season"),
  ];
  return parts.filter(Boolean).join(" · ");
}
