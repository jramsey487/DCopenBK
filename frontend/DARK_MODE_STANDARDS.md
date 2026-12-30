# DCopenBK theme and dark-mode standards

## Canonical rule

All new and updated UI styles must use semantic CSS variables from
`src/theme.css`. A component chooses a role (page surface, card surface,
primary text, secondary text, border, action, or status); it does not choose
a light- or dark-specific color itself.

## Semantic token roles

| Role | Token |
|---|---|
| Page background | `--surface-page` |
| Card / dialog background | `--surface-card` |
| Raised / selected surface | `--surface-raised` |
| Subtle surface | `--surface-subtle` |
| Primary / secondary / tertiary text | `--content-primary`, `--content-secondary`, `--content-tertiary` |
| Default / focus border | `--outline-default`, `--outline-focus` |
| Form controls | `--control-surface`, `--control-border`, `--control-placeholder` |
| Primary action | `--action-primary-bg`, `--action-primary-fg`, `--action-primary-hover` |
| Status | `--status-{success,warning,danger,info}-{fg,bg,border}` |

Brand identity colors and semantic status colors are intentional exceptions to
neutral foreground/surface roles. Do not replace them with arbitrary grays or
force every status into the same color.

## Rules for component CSS

- Do not hardcode ordinary text, page, card, dialog, or input colors.
- Do not add page-specific `:root[data-theme="dark"]` patches to compensate
  for a component using the wrong base token. Fix the component to use the
  semantic role.
- Keep component CSS responsible for layout, spacing, typography, and
  component-specific structure.
- Use explicit status tokens for success, warning, danger, and informational
  states. Check foreground/background contrast in both themes.
- Preserve intentional brand colors (for example, the DC Open navy and red)
  and image content.
- When using MUI, style its surfaces and text through the same semantic roles;
  do not assume a dark page background automatically changes MUI child colors.

## Review requirement

Every UI pull request must be checked in light and dark mode at desktop and
mobile widths. A passing build is not a visual approval. Review headings,
secondary copy, links, buttons, selected/disabled states, form placeholders,
dialogs, tables, badges, and empty/loading/error states.

The semantic token contract is covered by
`src/theme-contract.test.js`. Add new semantic roles to both palettes and to
that test whenever the contract grows.

## Current audit findings (December 2026)

The initial repository audit found:

- A shared palette already existed, but `theme.css` had grown to roughly
  39 KB and contained hundreds of dark-theme selector occurrences.
- There are dozens of component stylesheets. Several high-traffic stylesheets
  had no dark-specific rules while still containing literal light-theme
  colors or `var(..., #...)` fallbacks.
- Examples included the team page, schedule mobile view, ratings, check-in,
  and profile styles. This explains why a global dark palette alone did not
  guarantee readable components.
- The theme preference itself correctly applies `data-theme` to the root;
  the inconsistency is primarily in how component styles consume colors.

This change establishes the shared vocabulary and a regression test. The
remaining migration is deliberately incremental: move each component from
literal colors and legacy aliases to semantic roles, verify both themes, and
remove obsolete page-specific dark overrides as each component is migrated.


## First component migration pass

The first component pass moves these high-traffic stylesheets onto the semantic
theme roles rather than adding page-specific dark-mode overrides:

- Check-In list and card styles
- Teams page surfaces and warning/success treatments
- Schedule mobile/table/calendar surfaces
- Ratings page and data-grid surfaces
- Ballkid homepage cards, headings, secondary copy, and teammate avatars

The theme contract test also checks that these migrated styles do not regress
to the old Check-In/Schedule/MUI palette aliases, and that the homepage no
longer depends on fixed MUI palette fallbacks. This is a stylesheet migration,
not a claim that every nested widget or every route has completed visual QA.
