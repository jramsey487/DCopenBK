import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const profileCss = readFileSync(
  resolve(process.cwd(), "src/components/ballkid/ballkid-profile.css"),
  "utf8"
);

describe("ballkid profile theme contract", () => {
  it("uses canonical semantic tokens instead of legacy profile palette aliases", () => {
    expect(profileCss).not.toMatch(/--bp-(?:bg[0-2]|text[1-3]|border|success|danger)\b/);
  });

  it("uses semantic foreground and surface roles for personal information", () => {
    expect(profileCss).toMatch(/\.ballkid-profile-info-val\s*\{[^}]*color:\s*var\(--content-primary\)/s);
    expect(profileCss).toMatch(/\.ballkid-profile-info-key\s*\{[^}]*color:\s*var\(--content-secondary\)/s);
    expect(profileCss).toMatch(/\.ballkid-profile-card-v2\s*\{[^}]*background:\s*var\(--surface-card\)/s);
  });

  it("does not add profile-specific dark-mode color overrides", () => {
    expect(profileCss).not.toMatch(/:root\[data-theme="dark"\]/);
  });
});
