import type { ConversationCandidate } from "../domain/types.js";
import type { SourceAdapter, SourceSearchInput } from "./source.js";

export class PublicWebAdapter implements SourceAdapter {
  readonly id = "public_web" as const;
  readonly enabled = process.env.WEB_SEARCH_PROVIDER === "tavily" && Boolean(process.env.TAVILY_API_KEY);

  async search({ query, limit, since }: SourceSearchInput): Promise<ConversationCandidate[]> {
    if (!this.enabled) throw new Error("Public web adapter is disabled. Configure WEB_SEARCH_PROVIDER=tavily and TAVILY_API_KEY.");
    const response = await fetch("https://api.tavily.com/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ api_key: process.env.TAVILY_API_KEY, query, search_depth: "advanced", max_results: Math.min(limit, 20), include_answer: false }),
    });
    if (!response.ok) throw new Error(`Public web search failed (${response.status}).`);
    const payload = (await response.json()) as { results?: Array<{ url: string; title: string; content: string; published_date?: string }> };
    return (payload.results ?? []).flatMap((result) => {
      const publishedAt = result.published_date ? new Date(result.published_date).toISOString() : new Date().toISOString();
      if (since && publishedAt < since) return [];
      return [{ source: "public_web" as const, sourceId: result.url, canonicalUrl: result.url, title: result.title, body: result.content, publishedAt }];
    });
  }

  normalize(raw: unknown): ConversationCandidate {
    const item = raw as { url: string; title?: string; content?: string; published_date?: string };
    return { source: "public_web", sourceId: item.url, canonicalUrl: item.url, title: item.title ?? "Public discussion", body: item.content ?? "", publishedAt: item.published_date ? new Date(item.published_date).toISOString() : new Date().toISOString() };
  }
  getCanonicalId(candidate: ConversationCandidate) { return `${candidate.source}:${candidate.sourceId}`; }
  async fetchThread(sourceIdOrUrl: string): Promise<ConversationCandidate> {
    const url = new URL(sourceIdOrUrl);
    if (!['http:','https:'].includes(url.protocol)) throw new Error("Only public HTTP(S) URLs are supported.");
    if (/^(localhost|127\.|10\.|192\.168\.|169\.254\.|::1$|0\.0\.0\.0$)/i.test(url.hostname) || /^172\.(1[6-9]|2\d|3[01])\./.test(url.hostname)) throw new Error("Private or local network URLs are not permitted.");
    const response = await fetch(url, { redirect: "follow", headers: { "User-Agent": "DemandAgent/0.1 (+https://demand-agent.example.com)" } });
    if (!response.ok) throw new Error(`Public discussion fetch failed (${response.status}).`);
    const html = (await response.text()).slice(0, 1_000_000);
    const title = /<title[^>]*>([^<]+)<\/title>/i.exec(html)?.[1]?.replace(/\s+/g, " ").trim() ?? url.hostname;
    const body = html.replace(/<script[\s\S]*?<\/script>/gi, " ").replace(/<style[\s\S]*?<\/style>/gi, " ").replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim().slice(0, 30_000);
    return this.normalize({ url: response.url, title, content: body, published_date: new Date().toISOString() });
  }

  async health() {
    return this.enabled
      ? { ok: true, detail: "Tavily is configured; live search is checked on use." }
      : { ok: false, detail: "Provider credentials not configured." };
  }
}
