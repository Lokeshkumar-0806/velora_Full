import { afterEach, expect, it, vi } from "vitest";
import { apiUpload, startupRead } from "../src/lib/api";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("waits through startup failures and never resends an interrupted upload", async () => {
  vi.useFakeTimers();
  const send = vi.fn().mockRejectedValueOnce(new TypeError("Failed to fetch"))
    .mockResolvedValueOnce(new Response("", { status: 502 }))
    .mockResolvedValueOnce(new Response('{"status":"ok"}'))
    .mockRejectedValueOnce(new TypeError("Failed to fetch"));
  vi.stubGlobal("fetch", send);
  const result = expect(apiUpload("/products", new FormData())).rejects.toThrow("Upload interrupted");
  await vi.advanceTimersByTimeAsync(4000);
  await result;
  expect(send.mock.calls.map(([, options]) => options.method ?? "GET"))
    .toEqual(["GET", "GET", "GET", "POST"]);
});

it("does not retry a permanent error", async () => {
  const send = vi.fn().mockResolvedValue(new Response("", { status: 403 }));
  vi.stubGlobal("fetch", send);
  await expect(startupRead("/firebase/config")).rejects.toMatchObject({ status: 403 });
  expect(send).toHaveBeenCalledTimes(1);
});

it("keeps checking readiness through fast 502s and a slow cold start before one POST", async () => {
  vi.useFakeTimers();
  const start = performance.now();
  const send = vi.fn(async (_url: string, options: RequestInit) => {
    const elapsed = performance.now() - start;
    if (options.method === "POST") return Response.json(["saved"]);
    if (elapsed < 18_000) {
      await new Promise(resolve => setTimeout(resolve, 500));
      return new Response("", { status: 502 });
    }
    // Render started routing requests before the app was ready at ~57 s.
    const wait = Math.max(0, 57_000 - elapsed);
    await new Promise(resolve => setTimeout(resolve, Math.min(10_000, wait)));
    if (wait > 10_000) throw new DOMException("Timed out", "TimeoutError");
    return Response.json({ status: "ok" });
  });
  vi.stubGlobal("fetch", send);
  const result = expect(apiUpload("/products", new FormData())).resolves.toEqual(["saved"]);
  await vi.advanceTimersByTimeAsync(55_000);
  expect(send.mock.calls.some(([, o]) => o.method === "POST")).toBe(false);
  await vi.advanceTimersByTimeAsync(20_000);
  await result;
  expect(send.mock.calls.filter(([, o]) => o.method === "POST")).toHaveLength(1);
});

it("stops after the startup budget without posting if the API stays unavailable", async () => {
  vi.useFakeTimers();
  const send = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
  vi.stubGlobal("fetch", send);
  const result = expect(apiUpload("/products", new FormData())).rejects.toThrow("temporarily unavailable");
  await vi.advanceTimersByTimeAsync(75_000);
  await result;
  expect(send.mock.calls.every(([, o]) => !o.method || o.method === "GET")).toBe(true);
});
