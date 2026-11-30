import type { ConversationCandidate } from "../domain/types.js";
import type { SourceAdapter, SourceSearchInput } from "./source.js";

type RedditListing = {
  data?: { children?: Array<{ data?: Record<string, unknown> }> };
};

export class RedditAdapter implements SourceAdapter {
  readonly id = "reddit" as const;
  readonly enabled = Boolean(process.env.REDDIT_CLIENT_ID && process.env.REDDIT_CLIENT_SECRET);
  private token?: { value: string; expiresAt: number };

  private async accessToken(): Promise<string> {
    if (!this.enabled) throw new Error("Reddit adapter is disabled: add REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET.");
    if (this.token && this.token.expiresAt > Date.now() + 60_000) return this.token.value;
    const basic = Buffer.from(`${process.env.REDDIT_CLIENT_ID}:${process.env.REDDIT_CLIENT_SECRET}`).toString("base64");
    const body = new URLSearchParams({ grant_type: "client_credentials" });
    const response = await fetch("https://www.reddit.com/api/v1/access_token", {
      method: "POST",
      headers: { Authorization: `Basic ${basic}`, "Content-Type": "application/x-www-form-urlencoded", "User-Agent": process.env.REDDIT_USER_AGENT ?? "demand-agent/0.1.0" },
      body,
    });
    if (!response.ok) throw new Error(`Reddit authentication failed (${response.status}).`);
    const json = (await response.json()) as { access_token: string; expires_in: number };
    this.token = { value: json.access_token, expiresAt: Date.now() + json.expires_in * 1_000 };
    return json.access_token;
  }

  async search({ query, limit, since }: SourceSearchInput): Promise<ConversationCandidate[]> {
    const token = await this.accessToken();
    const url = new URL("https://oauth.reddit.com/search");
    url.searchParams.set("q", query);
    url.searchParams.set("sort", "new");
    url.searchParams.set("type", "link");
    url.searchParams.set("limit", String(Math.min(limit, 100)));
    url.searchParams.set("restrict_sr", "false");
    const response = await fetch(url, { headers: { Authorization: `Bearer ${token}`, "User-Agent": process.env.REDDIT_USER_AGENT ?? "demand-agent/0.1.0" } });
    if (!response.ok) throw new Error(`Reddit search failed (${response.status}).`);
    const payload = (await response.json()) as RedditListing;
    return (payload.data?.children ?? []).flatMap(({ data }) => {
      if (!data) return [];
      const candidate = this.normalize(data);
      const publishedAt = candidate.publishedAt;
      if (since && publishedAt < since) return [];
      return [candidate];
    });
  }

  normalize(raw: unknown): ConversationCandidate {
    const data = raw as Record<string, unknown>;
    const threadStatus = data.removed_by_category ? "removed" : data.author === "[deleted]" ? "deleted" : data.locked || data.archived ? "closed" : "open";
    return { source: "reddit", sourceId: String(data.name ?? data.id), canonicalUrl: `https://reddit.com${String(data.permalink ?? "")}`, title: String(data.title ?? "Untitled discussion"), body: String(data.selftext ?? data.body ?? ""), authorHandle: data.author ? `u/${String(data.author)}` : undefined, community: data.subreddit_name_prefixed ? String(data.subreddit_name_prefixed) : undefined, publishedAt: new Date(Number(data.created_utc) * 1_000).toISOString(), metadata: { score: data.score, numComments: data.num_comments, canonicalFreshnessVerified: true, publishedAtSource: "reddit_api", observedAt: new Date().toISOString(), threadStatus } };
  }

  getCanonicalId(candidate: ConversationCandidate) { return `${candidate.source}:${candidate.sourceId}`; }

  async fetchThread(sourceIdOrUrl: string): Promise<ConversationCandidate> {
    const token = await this.accessToken();
    const path = sourceIdOrUrl.startsWith("http") ? new URL(sourceIdOrUrl).pathname : `/comments/${sourceIdOrUrl.replace(/^t3_/, "")}`;
    const response = await fetch(`https://oauth.reddit.com${path}.json?limit=50&depth=3`, { headers: { Authorization: `Bearer ${token}`, "User-Agent": process.env.REDDIT_USER_AGENT ?? "demand-agent/0.1.0" } });
    if (!response.ok) throw new Error(`Reddit thread fetch failed (${response.status}).`);
    const payload = await response.json() as any[];
    const post = payload?.[0]?.data?.children?.[0]?.data;
    if (!post) throw new Error("Reddit thread was not found.");
    const comments: string[] = [];
    const walk = (nodes: any[]) => { for (const node of nodes ?? []) { const data = node?.data; if (typeof data?.body === "string") comments.push(`${data.author === post.author ? "Author follow-up" : "Reply"}: ${data.body}`); const children = data?.replies?.data?.children; if (Array.isArray(children)) walk(children); } };
    walk(payload?.[1]?.data?.children ?? []);
    return { ...this.normalize(post), body: [String(post.selftext ?? ""), ...comments.slice(0, 30)].filter(Boolean).join("\n\n"), metadata: { score: post.score, numComments: post.num_comments, threadContextIncluded: true } };
  }

  async health() {
    if (!this.enabled) return { ok: false, detail: "Credentials not configured." };
    try { await this.accessToken(); return { ok: true, detail: "OAuth client credentials accepted." }; }
    catch (error) { return { ok: false, detail: error instanceof Error ? error.message : "Unknown error" }; }
  }
}
