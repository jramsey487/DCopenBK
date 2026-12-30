import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

// Vitest runs from the frontend package root. Using process.cwd() avoids
// relying on import.meta.url, which may be transformed to a non-file URL.
const themeCss = readFileSync(resolve(process.cwd(), "src/theme.css"), "utf8");

function getLastRuleBlock(selector, token) {
  const declaration = `${token}:`;
  const tokenIndex =
    selector === ":root {" ? themeCss.indexOf(declaration) : themeCss.lastIndexOf(declaration);
  const start = themeCss.lastIndexOf(selector, tokenIndex);
  if (start < 0 || tokenIndex < start) return "";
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
    "--surface-overlay",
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
    "--action-primary-hover",
    "--status-success-fg",
    "--status-success-bg",
    "--status-success-border",
    "--status-warning-fg",
    "--status-warning-bg",
    "--status-warning-border",
    "--status-danger-fg",
    "--status-danger-bg",
    "--status-danger-border",
    "--status-info-fg",
    "--status-info-bg",
    "--status-info-border",
  ];

  it("defines every semantic role in the light palette", () => {
    const block = getLastRuleBlock(":root {", "--surface-page");
    expect(block).not.toBe("");
    for (const token of requiredTokens) {
      expect(block.includes(`${token}:`), `missing light token ${token}`).toBe(true);
    }
  });

  it("defines every semantic role in the dark palette", () => {
    const block = getLastRuleBlock(':root[data-theme="dark"] {', "--surface-page");
    expect(block).not.toBe("");
    for (const token of requiredTokens) {
      expect(block.includes(`${token}:`), `missing dark token ${token}`).toBe(true);
    }
  });

  it("keeps the app boundary tied to semantic surface and text tokens", () => {
    expect(themeCss).toContain("color: var(--content-primary);");
    expect(themeCss).toContain("background-color: var(--surface-page);");
    expect(themeCss).toContain("color-scheme: dark;");
  });
});


describe("migrated high-traffic component styles", () => {
  const migratedStyles = [
    "src/components/lists/checkin-page.css",
    "src/components/teams/teams-page.css",
    "src/components/schedule/schedule-mobile.css",
    "src/components/ratings/ratings-page.css",
    "src/components/ballkid-home.css",
  ].map((path) => readFileSync(resolve(process.cwd(), path), "utf8"));

  it("uses semantic roles instead of legacy page palette aliases", () => {
    for (const css of migratedStyles) {
      expect(css).not.toMatch(/--(?:bl|sched|mui-palette)-(?:bg|text|border|palette)-[a-z0-9-]+/);
      expect(css).not.toMatch(/--tp-(?!purple)[a-z0-9-]+/);
      expect(css).not.toMatch(/var\(--(?:surface|content|outline|status|action|control)-[a-z0-9-]+\s*,/);
    }
  });

  it("does not leave the ballkid homepage tied to fixed MUI palette fallbacks", () => {
    const homeCss = readFileSync(
      resolve(process.cwd(), "src/components/ballkid-home.css"),
      "utf8"
    );
    expect(homeCss).not.toContain("--mui-palette-");
    expect(homeCss).toContain("var(--content-secondary)");
    expect(homeCss).toContain("var(--surface-card)");
  });
});

describe("shared MUI tab dark-mode contrast", () => {
  it("defines readable semantic colors for inactive, selected, and disabled tabs", () => {
    expect(themeCss).toContain(':root[data-theme="dark"] .MuiTab-root');
    expect(themeCss).toContain("color: var(--content-secondary);");
    expect(themeCss).toContain(':root[data-theme="dark"] .MuiTab-root.Mui-selected');
    expect(themeCss).toContain("color: var(--status-info-fg);");
    expect(themeCss).toContain(':root[data-theme="dark"] .MuiTab-root.Mui-disabled');
    expect(themeCss).toContain("color: var(--content-tertiary);");
  });
});
