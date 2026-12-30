import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

const themeCss = readFileSync(new URL("./theme.css", import.meta.url), "utf8");

function getLastRuleBlock(selector) {
  const start = themeCss.lastIndexOf(selector);
  if (start < 0) return "";
  const open = themeCss.indexOf("{", start);
  const close = themeCss.indexOf("}", open);
  return open < 0 || close < 0 ? "" : themeCss.slice(open + 1, close);
}

describe("semantic theme contract", () => {
  const requiredTokens = [
    "--surface-page",
    "--surface-card",
    "--surface-raised",
    "--surface-subtle",
    "--content-primary",
    "--content-secondary",
    "--content-tertiary",
    "--outline-default",
    "--outline-focus",
    "--control-surface",
    "--control-border",
    "--control-placeholder",
    "--action-primary-bg",
    "--action-primary-fg",
    "--status-success-fg",
    "--status-warning-fg",
    "--status-danger-fg",
    "--status-info-fg",
  ];

  it("defines every semantic role in the light palette", () => {
    const block = getLastRuleBlock(":root {");
    expect(block).not.toBe("");
    for (const token of requiredTokens) {
      expect(block, `missing light token ${token}`).toMatch(
        new RegExp(`(^|\\n)\\s*${token.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\$&")}\\s*:`)
      );
    }
  });

  it("defines every semantic role in the dark palette", () => {
    const block = getLastRuleBlock(':root[data-theme="dark"] {');
    expect(block).not.toBe("");
    for (const token of requiredTokens) {
      expect(block, `missing dark token ${token}`).toMatch(
        new RegExp(`(^|\\n)\\s*${token.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\$&")}\\s*:`)
      );
    }
  });

  it("keeps the app boundary tied to semantic surface and text tokens", () => {
    expect(themeCss).toContain("color: var(--content-primary);");
    expect(themeCss).toContain("background-color: var(--surface-page);");
    expect(themeCss).toContain("color-scheme: dark;");
  });
});
