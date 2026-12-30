import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "./api";

afterEach(() => vi.restoreAllMocks());

describe("api() errors", () => {
  it("passes the server's 429 message and Retry-After through", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(
      JSON.stringify({ detail: "Too many photos. Please try again in 3 minutes.", code: "rate_limited" }),
      { status: 429, headers: { "Retry-After": "170" } }));
    const err = (await api("/api/recognize").catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.message).toMatch(/3 minutes/);
    expect(err.retryAfter).toBe(170);
  });

  it("has a friendly fallback for a bare 429", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("", { status: 429 }));
    const err = (await api("/api/x").catch((e: unknown) => e)) as ApiError;
    expect(err.message).toMatch(/wait a moment/);
  });
});
