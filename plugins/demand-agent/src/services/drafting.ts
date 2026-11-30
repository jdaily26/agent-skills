import OpenAI from "openai";
import type { BusinessProfile, Opportunity } from "../domain/types.js";

export function buildDraftingMessages(input: { opportunity: Opportunity; business: BusinessProfile; tone?: "helpful" | "concise" | "technical"; lessPromotional?: boolean }) {
  const { opportunity, business } = input;
  const redditInstructions = opportunity.source === "reddit"
    ? `\n\nFor Reddit, sound like a friendly person in the community, not a marketer or an assistant. Keep the reply conversational and concise. Use natural contractions and ordinary words. Never use em dashes. Refer to at least one concrete detail from the post. Lead with the useful point instead of a canned compliment. Avoid openings such as \"This is a great brief,\" \"This is such a cool idea,\" or \"I'd be happy to help.\" Ask no more than two questions, and only when they move the conversation forward. Do not repeat the post, over-explain, stack compliments, or end with a generic call to action. If the business is being offered, disclose the affiliation naturally and do not claim capabilities, capacity, pricing, turnaround, or experience that the Business Profile does not establish.`
    : "";

  return [
    {
      role: "system" as const,
      content: `Write a genuinely useful public-community response. Answer the question first. Never fake experience or independence. Avoid generic AI language and promotional framing. Disclose affiliation before mentioning the product. Return only the draft.${redditInstructions}`,
    },
    {
      role: "user" as const,
      content: `Source: ${opportunity.source}${opportunity.community ? ` (${opportunity.community})` : ""}\nCommunity post:\n${opportunity.title}\n${opportunity.body}\n\nBusiness: ${business.name} - ${business.productDescription}\nConfirmed services: ${business.services.join(", ") || "None specified"}\nTone: ${input.tone ?? "helpful"}. Less promotional: ${input.lessPromotional ?? true}.`,
    },
  ];
}

export function sanitizeDraft(draft: string) {
  return draft.replace(/\s*—\s*/g, ", ").replace(/,\s*,/g, ",").trim();
}

export async function draftHelpfulResponse(input: { opportunity: Opportunity; business: BusinessProfile; tone?: "helpful" | "concise" | "technical"; lessPromotional?: boolean }) {
  if (!process.env.OPENAI_API_KEY) {
    return {
      state: "credential_required" as const,
      draft: "",
      warnings: ["Add OPENAI_API_KEY to generate a response draft. Nothing was posted."],
    };
  }
  const client = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });
  const response = await client.responses.create({
    model: process.env.OPENAI_RESPONSE_MODEL ?? "gpt-5-mini",
    input: buildDraftingMessages(input),
  });
  return { state: "ok" as const, draft: sanitizeDraft(response.output_text), warnings: ["Review community rules and disclose your affiliation before posting.", "Spot Buying Signals never publishes this draft automatically."] };
}
