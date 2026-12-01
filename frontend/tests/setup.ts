import "@testing-library/jest-dom";

// Mock matchMedia for jsdom
Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }),
});

// Polyfill crypto.randomUUID if not present
if (!globalThis.crypto) {
  // @ts-expect-error polyfill
  globalThis.crypto = {};
}
if (!globalThis.crypto.randomUUID) {
  globalThis.crypto.randomUUID = () =>
    ("11111111-2222-3333-4444-" + Math.random().toString(36).substring(2, 14)) as `${string}-${string}-${string}-${string}-${string}`;
}
