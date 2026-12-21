import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MIN_REFRESH_GAP_MS, POLL_INTERVAL_MS, useLiveRefresh } from "./liveRefresh";

let visibility: DocumentVisibilityState = "visible";

beforeEach(() => {
  vi.useFakeTimers();
  visibility = "visible";
  vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visibility);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const focusWindow = () => window.dispatchEvent(new Event("focus"));

describe("useLiveRefresh", () => {
  it("powrót do okna odświeża, ale nie częściej niż co 10 s", () => {
    const refresh = vi.fn();
    renderHook(() => useLiveRefresh(refresh));

    focusWindow();                                   // tuż po wejściu na widok – dane są świeże
    expect(refresh).not.toHaveBeenCalled();

    vi.advanceTimersByTime(MIN_REFRESH_GAP_MS);
    focusWindow();
    expect(refresh).toHaveBeenCalledTimes(1);

    vi.advanceTimersByTime(2_000);
    focusWindow();                                   // szybkie przełączanie okien
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("co minutę odświeża widoczną kartę, a ukrytej nie", () => {
    const refresh = vi.fn();
    renderHook(() => useLiveRefresh(refresh));

    vi.advanceTimersByTime(POLL_INTERVAL_MS);
    expect(refresh).toHaveBeenCalledTimes(1);

    visibility = "hidden";
    vi.advanceTimersByTime(POLL_INTERVAL_MS * 3);
    expect(refresh).toHaveBeenCalledTimes(1);

    visibility = "visible";
    document.dispatchEvent(new Event("visibilitychange"));   // powrót do karty – od razu świeże dane
    expect(refresh).toHaveBeenCalledTimes(2);
  });

  it("wyłączone (np. bez zalogowania) nie robi nic, a po odmontowaniu przestaje", () => {
    const refresh = vi.fn();
    renderHook(() => useLiveRefresh(refresh, false));
    vi.advanceTimersByTime(POLL_INTERVAL_MS * 2);
    expect(refresh).not.toHaveBeenCalled();

    const other = vi.fn();
    const { unmount } = renderHook(() => useLiveRefresh(other));
    unmount();
    vi.advanceTimersByTime(POLL_INTERVAL_MS * 2);
    expect(other).not.toHaveBeenCalled();
  });
});
