import { createClient } from "@supabase/supabase-js";
import Stripe from "stripe";

export async function handleStripeWebhook(rawBody: Buffer, signature: string) {
  if (!process.env.STRIPE_SECRET_KEY || !process.env.STRIPE_WEBHOOK_SECRET || !process.env.SUPABASE_URL || !process.env.SUPABASE_SERVICE_ROLE_KEY) throw new Error("Stripe or Supabase webhook configuration is incomplete.");
  const stripe = new Stripe(process.env.STRIPE_SECRET_KEY);
  const event = stripe.webhooks.constructEvent(rawBody, signature, process.env.STRIPE_WEBHOOK_SECRET);
  if (!["customer.subscription.created", "customer.subscription.updated", "customer.subscription.deleted"].includes(event.type)) return { handled: false, type: event.type };
  const subscription = event.data.object as Stripe.Subscription;
  const workspaceId = subscription.metadata.workspace_id;
  const planKey = subscription.metadata.plan_key;
  if (!workspaceId || !planKey) throw new Error("Stripe subscription metadata must include workspace_id and plan_key.");
  const db = createClient(process.env.SUPABASE_URL, process.env.SUPABASE_SERVICE_ROLE_KEY, { auth: { persistSession: false } });
  const { data: plan, error: planError } = await db.from("plans").select("id").eq("key", planKey).single();
  if (planError) throw planError;
  const { error } = await db.from("subscriptions").upsert({ workspace_id: workspaceId, plan_id: plan.id, provider: "stripe", provider_customer_id: String(subscription.customer), provider_subscription_id: subscription.id, status: subscription.status, current_period_end: new Date((subscription.items.data[0]?.current_period_end ?? Math.floor(Date.now() / 1000)) * 1_000).toISOString() }, { onConflict: "workspace_id" });
  if (error) throw error;
  return { handled: true, type: event.type };
}
