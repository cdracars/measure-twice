import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("./theme.js", import.meta.url), "utf8");
const key = "measure-twice-theme";

// Runs theme.js as a classic head script against the browser surface it uses.
function load({ stored, dark = false, storage = "ok", select = true } = {}) {
  const data = new Map([["course-progress", "keep"]]);
  if (stored !== undefined) data.set(key, stored);
  const refuse = () => { throw new Error("SecurityError"); };
  const localStorage = {
    getItem: name => data.get(name) ?? null,
    setItem: (name, value) => data.set(name, String(value)),
    removeItem: name => data.delete(name),
    clear: () => assert.fail("localStorage.clear() must not be called"),
  };
  if (storage === "broken") Object.assign(localStorage, { getItem: refuse, setItem: refuse, removeItem: refuse });

  const media = Object.assign(new EventTarget(), { matches: dark });
  const selector = Object.assign(new EventTarget(), { value: "system" });
  const documentElement = { dataset: {} };
  const document = Object.assign(new EventTarget(), {
    documentElement,
    getElementById: id => (select && id === "theme-select" ? selector : null),
  });
  const context = { document, matchMedia: query => {
    assert.equal(query, "(prefers-color-scheme: dark)");
    return media;
  } };
  Object.defineProperty(context, "localStorage", {
    get: storage === "blocked" ? refuse : () => localStorage,
  });
  context.window = context;
  vm.runInNewContext(source, context);

  return {
    data,
    selector,
    theme: () => documentElement.dataset.theme,
    ready: () => document.dispatchEvent(new Event("DOMContentLoaded")),
    choose(value) {
      selector.value = value;
      selector.dispatchEvent(new Event("change"));
    },
    os(matches) {
      media.matches = matches;
      media.dispatchEvent(new Event("change"));
    },
  };
}

test("the effective theme is set before the DOM is ready", () => {
  assert.equal(load().theme(), "light");
  assert.equal(load({ dark: true }).theme(), "dark");
  assert.equal(load({ stored: "light", dark: true }).theme(), "light");
  assert.equal(load({ stored: "dark" }).theme(), "dark");
});

test("loading never writes a preference, and unknown values mean system", () => {
  assert.equal(load({ dark: true }).data.has(key), false);
  const page = load({ stored: "sepia", dark: true });
  page.ready();
  assert.equal(page.theme(), "dark");
  assert.equal(page.selector.value, "system");
});

test("the selector shows the saved preference once the DOM is ready", () => {
  const page = load({ stored: "dark" });
  page.ready();
  assert.equal(page.selector.value, "dark");
});

test("system follows live OS changes; an explicit choice does not", () => {
  const page = load();
  page.ready();
  page.os(true);
  assert.equal(page.theme(), "dark");
  page.choose("light");
  page.os(false);
  page.os(true);
  assert.equal(page.theme(), "light");
});

test("only explicit choices are stored, without touching other keys", () => {
  const page = load({ dark: true });
  page.ready();
  page.choose("light");
  assert.equal(page.theme(), "light");
  assert.equal(page.data.get(key), "light");
  page.choose("system");
  assert.equal(page.theme(), "dark");
  assert.equal(page.data.has(key), false);
  assert.equal(page.data.get("course-progress"), "keep");
});

test("unavailable storage still allows choosing a theme", () => {
  for (const storage of ["broken", "blocked"]) {
    const page = load({ storage, dark: true });
    assert.equal(page.theme(), "dark");
    page.ready();
    page.choose("light");
    assert.equal(page.theme(), "light");
    page.choose("system");
    assert.equal(page.theme(), "dark");
  }
});

test("a page without the selector keeps its theme", () => {
  const page = load({ select: false, dark: true });
  page.ready();
  assert.equal(page.theme(), "dark");
});
