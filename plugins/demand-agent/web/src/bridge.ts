import type { ToolOutput } from "./types";

let requestId = 0;
const pending = new Map<number, { resolve: (value: any) => void; reject: (error: Error) => void }>();

export function subscribeToToolOutput(onOutput: (output: ToolOutput) => void) {
  if (window.openai?.toolOutput) onOutput(window.openai.toolOutput);
  const handler = (event: MessageEvent) => {
    const message = event.data;
    if (!message || message.jsonrpc !== "2.0") return;
    if (message.method === "ui/notifications/tool-result") {
      const output = message.params?.structuredContent ?? message.params?.result?.structuredContent;
      if (output) onOutput(output as ToolOutput);
    }
    if (typeof message.id === "number" && pending.has(message.id)) {
      const entry = pending.get(message.id)!;
      pending.delete(message.id);
      if (message.error) entry.reject(new Error(message.error.message));
      else entry.resolve(message.result);
    }
  };
  window.addEventListener("message", handler);
  return () => window.removeEventListener("message", handler);
}

function bridgeRequest(method: string, params: Record<string, unknown>) {
  const id = ++requestId;
  window.parent.postMessage({ jsonrpc: "2.0", id, method, params }, "*");
  return new Promise<any>((resolve, reject) => {
    pending.set(id, { resolve, reject });
    window.setTimeout(() => { if (pending.delete(id)) reject(new Error("The host did not respond.")); }, 15_000);
  });
}

export async function callTool(name: string, args: Record<string, unknown>): Promise<ToolOutput | undefined> {
  if (window.openai?.callTool) return (await window.openai.callTool(name, args)).structuredContent;
  const result = await bridgeRequest("tools/call", { name, arguments: args });
  return result?.structuredContent;
}

export async function openExternal(href: string) {
  if (window.openai?.openExternal) return window.openai.openExternal({ href });
  window.open(href, "_blank", "noopener,noreferrer");
}

export async function followUp(prompt: string) {
  if (window.openai?.sendFollowUpMessage) return window.openai.sendFollowUpMessage({ prompt });
  return bridgeRequest("ui/message", { role: "user", content: [{ type: "text", text: prompt }] });
}
