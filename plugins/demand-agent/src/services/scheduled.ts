import { createClient } from "@supabase/supabase-js";
import { RedditAdapter } from "../adapters/reddit.js";
import { PublicWebAdapter } from "../adapters/public-web.js";
import { DemandService } from "./demand.js";
import { SupabaseRepository } from "./repository.js";

export async function runDueMonitors(limit = 25) {
  if (!process.env.SUPABASE_URL || !process.env.SUPABASE_SERVICE_ROLE_KEY) return { processed: 0, failed: 0, state: "supabase_required" };
  const db = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY, { auth: { persistSession: false } });
  const repository = new SupabaseRepository(db);
  const { data: monitors, error } = await db.from("monitors").select("*").eq("enabled", true).lte("next_run_at", new Date().toISOString()).order("next_run_at").limit(limit);
  if (error) throw error;
  let processed = 0; let failed = 0;
  for (const monitor of monitors ?? []) {
    const context = { userId: "scheduled-worker", workspaceId: monitor.workspace_id, role: "admin" as const };
    const service = new DemandService(repository, [new RedditAdapter(), new PublicWebAdapter()]);
    const startedAt = new Date().toISOString();
    const { data: job } = await db.from("monitor_jobs").insert({ workspace_id: monitor.workspace_id, monitor_id: monitor.id, status: "running", started_at: startedAt, locked_at: startedAt, locked_by: "vercel-cron" }).select("id").single();
    try {
      const result = await service.search(context, { query: monitor.query, sources: monitor.sources, minimumScore: monitor.minimum_score, limit: 50 });
      const intervalHours = monitor.frequency === "hourly" ? 1 : monitor.frequency === "weekly" ? 168 : 24;
      await db.from("monitors").update({ last_run_at: startedAt, next_run_at: new Date(Date.now() + intervalHours * 3_600_000).toISOString() }).eq("id", monitor.id);
      if (job) await db.from("monitor_jobs").update({ status: result.state === "ok" ? "completed" : "blocked", finished_at: new Date().toISOString(), error_code: result.state === "ok" ? null : result.state }).eq("id", job.id);
      processed += 1;
    } catch (cause) {
      if (job) await db.from("monitor_jobs").update({ status: "failed", finished_at: new Date().toISOString(), error_code: "monitor_failed", error_detail: cause instanceof Error ? cause.message.slice(0, 1_000) : "Unknown error" }).eq("id", job.id);
      failed += 1;
    }
  }
  return { processed, failed, state: "ok" };
}
