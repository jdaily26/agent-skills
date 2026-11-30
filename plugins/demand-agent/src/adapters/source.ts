import type { ConversationCandidate } from "../domain/types.js";

export interface SourceSearchInput {
  query: string;
  limit: number;
  since?: string;
}

export interface SourceAdapter {
  readonly id: "reddit" | "public_web";
  readonly enabled: boolean;
  search(input: SourceSearchInput): Promise<ConversationCandidate[]>;
  fetchThread(sourceIdOrUrl: string): Promise<ConversationCandidate>;
  normalize(raw: unknown): ConversationCandidate;
  getCanonicalId(candidate: ConversationCandidate): string;
  health(): Promise<{ ok: boolean; detail: string }>;
}
