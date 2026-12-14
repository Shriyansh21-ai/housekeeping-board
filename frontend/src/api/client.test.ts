import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, request } from "./client";

function fakeResponse(status: number, body: string): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => body,
  } as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client error mapping", () => {
  it("maps a 4xx {error,message} body to an ApiError verbatim", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        fakeResponse(409, JSON.stringify({ error: "room_not_occupied", message: "Room 101 is not occupied." })),
      ),
    );
    const err = (await request("/api/rooms/101/checkout", { method: "POST" }).catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("room_not_occupied");
    expect(err.message).toBe("Room 101 is not occupied.");
    expect(err.status).toBe(409);
  });

  it("maps a network failure to code 'network' with a null status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );
    const err = (await request("/api/rooms").catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("network");
    expect(err.status).toBeNull();
  });

  it("maps a 5xx / non-JSON response to code 'server'", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => fakeResponse(502, "<html>Bad Gateway</html>")),
    );
    const err = (await request("/api/rooms").catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("server");
    expect(err.status).toBe(502);
  });
});
