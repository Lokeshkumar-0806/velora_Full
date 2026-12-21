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
