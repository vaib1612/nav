---
name: "NAVWatch Obsidian Ledger"
description: "Cinematic dark-mode financial ledger design system with deep obsidian surfaces, subtle glassmorphic cards, crisp tabular typography, emerald gains, coral declines, and gold accents."
---

## Overview

NAVWatch is an exact historical mutual fund NAV ledger designed for serious retail investors and analysts in India who demand precision, zero guesswork, and verifiable calculations. The interface embodies a **warm editorial beige** light-mode aesthetic: soft sand and parchment grounds (`#F5EFE6`) anchor high-contrast espresso-ink financial figures, elevated cream glassmorphic cards separate analytical modules cleanly, and deep emerald, coral, and amber-gold accents communicate gains, declines, and active focus with clinical clarity.

## Colors

The palette anchors on a warm beige ground (`#F5EFE6`) with elevated ivory-cream cards (`#FBF8F3`) and soft sand inputs (`#EFE7DA`) for effortless daytime legibility.

- **Gold (`#B45309`):** Primary brand and interactive accent for primary CTAs, active fund pills, and focus rings.
- **Emerald (`#15803D`):** Semantic gain indicator for positive NAV changes and up-day metrics.
- **Coral (`#DC2626`):** Semantic decline indicator for negative NAV changes, drawdowns, and down-day metrics.

```yaml
colors:
  obsidian: "#F5EFE6"
  on-obsidian: "#1C1917"
  surface: "#F5EFE6"
  on-surface: "#1C1917"
  surface-low: "#EFE7DA"
  on-surface-low: "#1C1917"
  surface-container: "#FBF8F3"
  on-surface-container: "#292524"
  surface-high: "#E5DBC9"
  on-surface-high: "#1C1917"
  on-surface-muted: "#57534E"
  outline: "#D6CBB8"
  outline-subtle: "#B8AA94"
  primary: "#92400E"
  on-primary: "#FFFFFF"
  gold: "#92400E"
  on-gold: "#FFFFFF"
  gold-container: "#FEF3C7"
  on-gold-container: "#78350F"
  emerald: "#166534"
  on-emerald: "#FFFFFF"
  emerald-container: "#DCFCE7"
  on-emerald-container: "#14532D"
  coral: "#B91C1C"
  on-coral: "#FFFFFF"
  coral-container: "#FEE2E2"
  on-coral-container: "#7F1D1D"
  chart-blue: "#0284C7"
  chart-purple: "#7C3AED"
```

## Typography

**Alata** provides geometric authority for display and section headings. **Instrument Sans** delivers clean, high-legibility UI copy and labels. **Spline Sans Mono** ensures exact alignment for 4-decimal NAV values, AMFI codes, percentages, and formula breakdowns. All numeric figures must use `tabular-nums`.

```yaml
typography:
  display-lg:
    fontFamily: "Alata"
    fontSize: 36px
    fontWeight: 400
    lineHeight: 44px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Alata"
    fontSize: 28px
    fontWeight: 400
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Alata"
    fontSize: 24px
    fontWeight: 400
    lineHeight: 32px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Alata"
    fontSize: 20px
    fontWeight: 400
    lineHeight: 28px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-lg:
    fontFamily: "Spline Sans Mono"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.2px
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  mono-sm:
    fontFamily: "Spline Sans Mono"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop uses a centered max-width container (`1280px`) with `24px` page margins and a `12-column` fluid grid (`16px` and `24px` gutters). The five tracked fund cards sit in an equal-weight `5-column` grid on desktop (`grid-cols-1 sm:grid-cols-2 lg:grid-cols-5`) so all five funds are immediately comparable in fixed order without ranking. Spacing follows a strict `4px` / `8px` base rhythm.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 24px
```

## Elevation & Depth

Cards and interactive panels use subtle **glassmorphism** (`bg-surface-container/80 backdrop-blur-md`) paired with crisp `1px` ghost borders (`border-outline`) rather than heavy drop shadows. Primary focus areas (such as the Hero Q&A box) elevate with a slightly higher surface tier and a subtle gold-tinted border highlight on focus.

## Shapes

Modern, disciplined rounding keeps analytical data approachable without feeling soft. Primary containers and cards use `12px` (`md`) or `16px` (`lg`) corners; interactive pills, threshold selectors, and status badges use `full` pill rounding; inputs and buttons use `8px` (`DEFAULT`) or `12px` (`md`).

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Interactions feel crisp and analytical. Hover and focus transitions resolve in `150ms` with `ease-out`, while expandable calculation drawers open smoothly over `200ms`. Nothing loops purely for decoration; the cold-start status indicator uses a subtle static or gentle indicator only when active.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  drawer-expand:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Precise, verifiable, and neutral. Never editorialize fund performance or rank funds.
- **Formatting:** All NAVs display `₹` with 4 decimal places and Indian number grouping (`₹ 234.4920`, `₹ 1,234.5678`). All negative values use the true Unicode minus sign (`−`, never a hyphen `-`). Dates follow `DD Mon YYYY` (`07 Dec 2026`).
- **Compliance:** The mandatory disclaimer `"Past performance doesn't guarantee future returns."` appears verbatim in the top bar, Q&A answer footer, and page footer.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
