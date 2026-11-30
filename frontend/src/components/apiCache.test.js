import { cacheGet, cacheSet, cacheHas, clearPageCache } from "./apiCache";

beforeEach(() => {
  clearPageCache();
});

test("clears cached page data when the session changes", () => {
  cacheSet("teams:assigned", [{ id: 1 }]);
  cacheSet("schedule:2026-11-30", [{ id: 2 }]);

  expect(cacheHas("teams:assigned")).toBe(true);
  clearPageCache();

  expect(cacheGet("teams:assigned")).toBeUndefined();
  expect(cacheHas("schedule:2026-11-30")).toBe(false);
});
