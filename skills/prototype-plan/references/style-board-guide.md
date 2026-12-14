# Stage 1 Style Board & Token Guide

Guidance for locking the Stage 1 visual theme and design tokens before writing
prototype feature code.

## Priority Order for Visual Direction

1. **Human designer board / Figma / visual spec:** Always take over human-authored
   visual boards first. Extract exact colors, type families, spacing, radii, and
   elevation rules into the Stage 1 token set without inventing alternatives.
2. **Existing repository `DESIGN.md` or theme tokens:** For brownfield additions
   or apps with an established design system, adopt the repository's locked
   tokens and mark only new semantic tokens needed by the feature.
3. **2–3 contrasting HTML/CSS style tiles (fallback only):** Generate tiles only
   when neither a designer board nor a locked repo theme answers the visual
   direction.

## Building Contrasting Style Tiles (When No Board Exists)

Keep each tile a single lightweight static HTML/CSS swatch page (never
multi-screen interactive flows or business logic). Contrast the 2–3 options
across genuine design axes rather than minor tint variations:

| Axis | Option A (Example: Dense Studio) | Option B (Example: Calm Daylight) | Option C (Example: High-Contrast Editorial) |
|---|---|---|---|
| **Surface & Polarity** | Deep slate neutral (`#0F1115` / `#171A21`), dark-first | Warm paper neutral (`#F7F5F0` / `#FFFFFF`), light-first | Crisp monochrome (`#FAFAFA` / `#FFFFFF` with ink `#111111`) |
| **Accent & Restraint** | Single electric cyan/cobalt focus accent | Muted sage/terracotta semantic accents | Sharp vermilion/amber signal accent |
| **Typography & Scale** | Geometric sans + tabular mono for dense data | Humanist sans headings + clean neutral body | High-contrast display header + compact utility UI font |
| **Density & Chrome** | 4px/8px tight grid, 1px hairline borders | Generous 12px/16px breathing room, soft shadows | Structured 2px rules, sharp 2px–4px radii |

Present each tile with:
- A one-sentence rationale explaining what product tension it favors.
- Sample swatches: background/surface stack, primary/muted text, accent + status
  colors (`success`, `warning`, `error`), heading/body/mono type specimen, and
  one static component sample (card/button/input/list row).
- Explicit prompt asking the user to pick one direction or name adjustments
  before locking tokens.

## Minimum Locked Token Set

Record these concrete tokens once confirmed so Stage 2 and handoff carry
unambiguous visual ground truth:
- **Colors:** `bg-canvas`, `bg-surface`, `bg-elevated`, `border-subtle`,
  `text-primary`, `text-secondary`, `accent-primary`, `status-success`,
  `status-warning`, `status-error`.
- **Typography:** `font-sans`, `font-mono` (if data-heavy), base size, heading
  scale, line heights, tabular-numeral policy.
- **Layout & Shape:** base spacing unit, container padding, border radii
  (`sm`, `md`, `lg`), focus-ring style.
- **Theme Policy:** `light-only`, `dark-only`, or `light+dark` parity required.
