import { describe, expect, it, vi } from "vitest";
import { authenticate } from "../src/server/auth.js";

describe("authentication", () => {
  it("fails safely when auth is required and no bearer token exists", async () => {
    const previous = process.env.AUTH_REQUIRED;
    process.env.AUTH_REQUIRED = "true";
    const status = vi.fn().mockReturnThis();
    const json = vi.fn();
    const setHeader = vi.fn();
    await authenticate({ headers: {} } as any, { status, json, setHeader } as any, vi.fn());
    expect(status).toHaveBeenCalledWith(401);
    expect(json).toHaveBeenCalledWith(expect.objectContaining({ error: "authentication_required" }));
    process.env.AUTH_REQUIRED = previous;
  });
});
