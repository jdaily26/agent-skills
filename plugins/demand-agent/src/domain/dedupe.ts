import { createHash } from "node:crypto";
import type { ConversationCandidate } from "./types.js";

export function normalizeCanonicalUrl(raw: string): string {
  const url = new URL(raw);
  url.hash = "";
  for (const key of [...url.searchParams.keys()]) {
    if (key.startsWith("utm_") || ["ref", "source"].includes(key)) url.searchParams.delete(key);
  }
  url.hostname = url.hostname.toLowerCase().replace(/^www\./, "");
  url.pathname = url.pathname.replace(/\/$/, "") || "/";
  return url.toString();
}

export function contentHash(candidate: Pick<ConversationCandidate, "title" | "body">): string {
  const normalized = `${candidate.title} ${candidate.body}`
    .toLowerCase()
    .replace(/https?:\/\/\S+/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
  return createHash("sha256").update(normalized).digest("hex");
}

export function deduplicate(candidates: ConversationCandidate[]): ConversationCandidate[] {
  const seen = new Set<string>();
  return candidates.filter((candidate) => {
    const key = `${candidate.source}:${candidate.sourceId || normalizeCanonicalUrl(candidate.canonicalUrl)}:${contentHash(candidate)}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}
