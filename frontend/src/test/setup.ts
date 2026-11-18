// Wspólne przygotowanie testów (Vitest + Testing Library w jsdom).
import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

import { setAccessToken } from "../api/client";

// jsdom nie implementuje okien modalnych <dialog>; wystarczy otwarcie i zamknięcie bez warstwy tła.
if (!HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    this.removeAttribute("open");
  };
}

// Wykresy Recharts mierzą kontener przez ResizeObserver, którego jsdom nie ma (wymiary i tak są zerowe).
if (!("ResizeObserver" in globalThis)) {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

afterEach(() => {
  cleanup();
  // Token żyje w module klienta API – bez czyszczenia przeciekałby między testami.
  setAccessToken(null);
});
