import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { markAnswered, resetServer, useServerWaking } from "./server";

const ok = () => new Response(JSON.stringify({ status: "ok" }), { status: 200 });

beforeEach(() => { vi.useFakeTimers(); resetServer(); });
afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

describe("waking the server", () => {
  it("shows the message after 3 s and hides it when the API answers", async () => {
    let answer!: (r: Response) => void;
    vi.spyOn(globalThis, "fetch").mockImplementation(() => new Promise((r) => { answer = r; }));
    const { result } = renderHook(() => useServerWaking());
    const p = api("/api/foods/meta");
    await act(async () => { await vi.advanceTimersByTimeAsync(2900); });
    expect(result.current).toBe(false);
    await act(async () => { await vi.advanceTimersByTimeAsync(200); });
    expect(result.current).toBe(true);
    await act(async () => { answer(ok()); await p; });
    expect(result.current).toBe(false);
  });

  it("doesn't blame a sleeping server for a slow request when it answered a moment ago", async () => {
    markAnswered();
    vi.spyOn(globalThis, "fetch").mockImplementation(() => new Promise(() => undefined));
    const { result } = renderHook(() => useServerWaking());
    void api("/api/foods/meta");
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(result.current).toBe(false);
  });

  it("waits for the server and retries when the proxy times out", async () => {
    const f = vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response("", { status: 504 })) // the request
      .mockResolvedValueOnce(new Response("", { status: 502 })) // health, still starting
      .mockResolvedValueOnce(ok()) // health
      .mockResolvedValueOnce(new Response(JSON.stringify({ token: "t" }), { status: 200 }));
    const p = api<{ token: string }>("/api/auth/login", { method: "POST", json: {} });
    await vi.advanceTimersByTimeAsync(10_000);
    await expect(p).resolves.toEqual({ token: "t" });
    expect(f).toHaveBeenCalledTimes(4);
  });
});
