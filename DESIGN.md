---
name: "DeltaAIG — Archival Prophecy Codex"
description: "Illuminated Dark World Prophecy Codex and Neo4j Knowledge Graph exploration system for Deltarune Chapters 1–5."
colors:
  prophecy-gold: "#e09f3e"
  prophecy-gold-hover: "#f0b354"
  graph-teal: "#2ec4b6"
  inkstone: "#12151f"
  folio: "#191d2b"
  tablet: "#202638"
  well: "#0d1018"
  rule: "#2e364f"
  rule-strong: "#434e70"
  parchment: "#f0e7d5"
  vellum: "#c7bfa8"
  ash: "#8d95ab"
  status-connected: "#4ade80"
  status-warn: "#f59e0b"
  status-failed: "#f43f5e"
typography:
  display:
    fontFamily: "Spectral, Georgia, 'Times New Roman', serif"
    fontSize: "56px"
    fontWeight: 500
    lineHeight: 1.05
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Spectral, Georgia, 'Times New Roman', serif"
    fontSize: "40px"
    fontWeight: 500
    lineHeight: 1.12
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Spectral, Georgia, 'Times New Roman', serif"
    fontSize: "26px"
    fontWeight: 500
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  body:
    fontFamily: "Figtree, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.55
    letterSpacing: "0em"
  label:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: "0.02em"
rounded:
  well: "8px"
  control: "10px"
  panel: "12px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "40px"
  section: "64px"
components:
  button-primary:
    backgroundColor: "{colors.prophecy-gold}"
    textColor: "{colors.inkstone}"
    rounded: "{rounded.control}"
    padding: "10px 18px"
  button-primary-hover:
    backgroundColor: "{colors.prophecy-gold-hover}"
  button-ghost:
    backgroundColor: "{colors.folio}"
    textColor: "{colors.parchment}"
    rounded: "{rounded.control}"
    padding: "10px 16px"
  button-ghost-hover:
    backgroundColor: "{colors.tablet}"
  input-search:
    backgroundColor: "{colors.well}"
    textColor: "{colors.parchment}"
    rounded: "{rounded.well}"
    padding: "8px 12px"
  chip-sample:
    backgroundColor: "{colors.folio}"
    textColor: "{colors.vellum}"
    rounded: "{rounded.well}"
    padding: "6px 14px"
  card-folio:
    backgroundColor: "{colors.folio}"
    textColor: "{colors.vellum}"
    rounded: "{rounded.panel}"
    padding: "20px"
  card-tablet:
    backgroundColor: "{colors.tablet}"
    textColor: "{colors.parchment}"
    rounded: "{rounded.panel}"
    padding: "24px 32px"
---

# Design System: DeltaAIG — Archival Prophecy Codex

## Overview

**Creative North Star: "The Archival Prophecy Codex"**

DeltaAIG treats *Deltarune* (Chapters 1–5) lore and live Neo4j graph traversal as an illuminated manuscript carved into dark inkstone slate. Rather than mimicking generic SaaS chat templates or loud neon-gaming chrome, every screen separates scholarly serif headings (`Spectral`) from neutral sans-serif dialogue and interface controls (`Figtree`) and crisp monospace Cypher metrics (`JetBrains Mono`).

Surfaces rely on quiet tonal stepping and deliberate 1px structural hairlines instead of decorative glow or blurry gradients. Prophecy Gold (`{colors.prophecy-gold}`) is rationed exclusively for primary user actions, while Verified Graph Teal (`{colors.graph-teal}`) traces live Neo4j focus rings, schema edges, and real-time Server-Sent Events (SSE) execution.

**Key Characteristics:**
- **Editorial Serif + Technical Sans + Mono Triad:** `Spectral` anchors all narrative titles while `Figtree` carries dialogue and `JetBrains Mono` locks tabular Cypher labels, Bolt URIs, and pipeline durations.
- **Ruled Inkstone Planes:** Depth is built by stepping between Well (`#0d1018`), Inkstone (`#12151f`), Folio (`#191d2b`), and Tablet (`#202638`) framed by `1px` rules (`#2e364f`).
- **Authentic Media Restraint:** Official *Deltarune* pixel art and Store screenshots sit inside crisp, uncropped `aspect-video` dark wells so in-game HUDs and text remain readable.
- **Bilingual Structural Parity:** Every label, placeholder, pipeline state, and prompt template preserves equivalent scannable density across Indonesian (`id`) and English (`en`).

## Colors

The palette anchors dark reading surfaces in cool inkstone slates warmed by parchment typography and disciplined gold/teal semantic signals.

### Primary
- **Prophecy Gold** (`#e09f3e`): Reserved for primary call-to-action buttons ("Start Asking", "Open Chatbot", "Query This Chapter"), text caret tint (`caret-color`), text selection wash (`rgba(224, 159, 62, 0.28)`), and active hover highlights.
- **Prophecy Gold Hover** (`#f0b354`): Interactive hover state on primary action buttons.

### Secondary
- **Verified Graph Teal** (`#2ec4b6`): Indicates live Knowledge Graph elements, `:focus-visible` keyboard outlines, running SSE pipeline stages, and highlighted Cypher relationship predicates (`[:CAN_CAST]`, `[:USES_SPELL]`).
- **Status Accents** (`#4ade80`, `#f59e0b`, `#f43f5e`): Compact indicator dots and status pills only (`Connected`, `Pending/Disconnected`, `Failed`).

### Neutral
- **Inkstone** (`#12151f`): Primary application canvas, landing page ground, and primary button label contrast ink against Prophecy Gold.
- **Folio** (`#191d2b`): Sticky top header surface, collapsible sidebar chrome, relationship ledger cards, and secondary ghost button base.
- **Tablet** (`#202638`): Elevated detail cards, Chapter Codex active folio, AI response containers, and secondary hover surfaces.
- **Well** (`#0d1018`): Recessed query input channels, Knowledge Graph SVG exploration well, and screenshot image backplates.
- **Rule & Strong Rule** (`#2e364f`, `#434e70`): Crisp `1px` borders, horizontal dividers, and scrollbar thumbs (`#2e364f` default, `#434e70` on hover).
- **Parchment, Vellum, and Ash** (`#f0e7d5`, `#c7bfa8`, `#8d95ab`): Warm archival text hierarchy for headings/active labels (`#f0e7d5`), primary reading copy (`#c7bfa8`), and metadata/muted cues (`#8d95ab`).

### Named Rules
**The Rationed Gold Rule.** Prophecy Gold (`#e09f3e`) marks user agency (submit buttons, active chapter borders, caret); never paint backgrounds, banners, or body text gold.

## Typography

**Display Font:** `Spectral` (fallback: `Georgia, 'Times New Roman', serif`)
**Body Font:** `Figtree` (fallback: `system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`)
**Label/Mono Font:** `JetBrains Mono` (fallback: `ui-monospace, SFMono-Regular, Menlo, monospace`)

**Character:** Literary serif headings establish a chronicle-like sense of weight and curation, while geometric sans UI copy keeps multi-turn AI responses and dense Neo4j schemas effortless to scan.

### Hierarchy
- **Display** (`500`, `40px` mobile / `56px` desktop, `1.05` line-height, `-0.025em` tracking): Landing hero `<h1>` thesis statement only (`Spectral`).
- **Headline** (`500`, `32px` mobile / `40px` desktop, `1.12` line-height, `-0.02em` tracking): Major section headings such as Chapter Coverage (`Spectral`).
- **Title** (`500`, `26px–30px`, `1.25` line-height, `-0.02em` tracking): Active Chapter Codex plate and asymmetric feature titles (`Spectral`).
- **Body** (`400`, `16px`, `1.55` line-height): Narrative paragraphs and chat messages, constrained to a `60ch–68ch` reading measure (`Figtree`).
- **Label / Code** (`500`, `12px–13px`, `0.02em` tracking): Bolt URIs, tabular counts (`.tabular-nums`), relationship types, and 7-stage trace timings (`JetBrains Mono`).

### Named Rules
**The Monospace Ledger Rule.** Every count (`584 nodes · 1,912 rels`), Cypher label (`[:DROPS]`), Bolt URI, and SSE duration uses `JetBrains Mono` with `font-variant-numeric: tabular-nums` so numbers align vertically.

## Layout

Content spans a centered `1220px` container on the landing experience (`px-4 sm:px-5 md:px-10`), anchored by a `68px` sticky top bar (`border-b border-[#2e364f]`). The first viewport splits into an asymmetric two-folio CSS Grid (`lg:grid-cols-[1.08fr_0.92fr]`, `gap-10 lg:gap-12`) so the thesis, live Neo4j query form, and verified Relationship Ledger all appear simultaneously above the `900px` desktop fold without stacking clutter.

In the workspace view, a resizable (`220px–460px`) collapsible Folio sidebar (`#191d2b`) flanks the fluid Chat Panel (`#12151f`) and toggleable SVG Knowledge Graph panel, scrolling independently via `.scroll-area` (`overscroll-behavior: contain`, `scrollbar-gutter: stable`).

## Elevation & Depth

DeltaAIG uses zero drop shadows (`box-shadow: none`) at rest and on hover; depth is communicated strictly through stepped inkstone luminance (`#0d1018` Well -> `#12151f` Inkstone -> `#191d2b` Folio -> `#202638` Tablet) separated by continuous `1px solid #2e364f` rules. Only fullscreen modals or temporary overlays introduce a backdrop scrim (`backdrop-blur-sm`).

### Named Rules
**The Zero-Shadow Tonal Step Rule.** Surfaces elevate by lightening slate inkstone values (`#12151f` -> `#191d2b` -> `#202638`) and sharpening rules rather than casting soft grey or colored drop shadows.

## Shapes

Corners stay restrained and scholarly (`8px` on recessed wells/chips, `10px` on interactive controls and media plates, `12px` on major folio/tablet containers). Horizontal hairline dividers (`divide-y divide-[#2e364f]`) replace nested card wrappers inside ledger tables and Chapter detail grids.

## Components

Every component pairs quiet dark surfaces with explicit `:focus-visible` keyboard outlines (`2px solid #2ec4b6`, `2px` offset) and crisp `150ms` cubic-bezier transitions.

### Buttons
- **Shape:** Gently rounded control corners (`10px` radius), `white-space: nowrap` to forbid multi-line button wrapping.
- **Primary (`.btn-gold-primary`):** Solid Prophecy Gold (`#e09f3e`) fill with Inkstone (`#12151f`) `14px` semibold ink (`padding: 10px 18px`, `border: 1px solid #e09f3e`).
- **Hover / Focus:** Transitions (`150ms cubic-bezier(0.16, 1, 0.3, 1)`) to `#f0b354` on hover; `:focus-visible` renders a `2px` `#2ec4b6` ring.
- **Secondary / Ghost (`.btn-codex-ghost`):** Folio (`#191d2b`) surface with `#2e364f` stroke and Parchment (`#f0e7d5`) `14px` medium text (`padding: 10px 16px`), shifting border to `#e09f3e` and surface to Tablet (`#202638`) on hover.

### Chips
- **Style:** Folio (`#191d2b`) background, `1px solid #2e364f` border, `8px` radius, `13px` Vellum (`#c7bfa8`) ink (`padding: 6px 14px`).
- **State:** Hovering shifts border to `#e09f3e` and text to Parchment (`#f0e7d5`). Inline metadata pills in `PipelineTrace` use tinted semantic wells (`#2ec4b6/15`, `#4ade80/15`, `#f43f5e/20`).

### Cards / Containers
- **Corner Style:** Panel corners (`12px` radius).
- **Background:** Folio (`.codex-panel`, `#191d2b`) for structural containers; Tablet (`.codex-tablet`, `#202638`) for emphasized Chapter or AI answer containers.
- **Shadow Strategy:** Flat `1px solid #2e364f` ruled perimeter with zero drop shadow.
- **Internal Padding:** `20px` on compact ledger folios, `24px–32px` on primary tablets.

### Inputs / Fields
- **Style:** Recessed Well (`#0d1018`) container with `1px solid #2e364f` stroke, `8px` radius, `padding: 8px 12px`, `15px` Parchment input ink and Ash (`#8d95ab`) placeholder.
- **Focus:** Container uses `focus-within:border-[#2ec4b6]` alongside a gold caret (`caret-color: #e09f3e`).

### Navigation
- Sticky `68px` Folio/Inkstone header (`border-b border-[#2e364f]`) featuring logo mark, desktop tab links (`Beranda` / `Chatbot` / `Koneksi Database`), live DB dot, bilingual switcher (`ID` / `EN`), and single-line Gold primary CTA. On `< 640px` viewports, secondary brand text hides so header actions fit cleanly on one row.

### Relationship Ledger & 7-Stage Pipeline Trace
- Hairline-divided tabular ledger (`divide-y divide-[#2e364f]`) displaying real-time Neo4j connection metrics (`bold://localhost:7687`), entity names, bracketed teal relationship tokens (`[:CAN_CAST]`), and linked targets; paired inside chat with an expandable 7-stage SSE pipeline drawer showing live timers and skipped/completed states.

## Do's and Don'ts

### Do:
- **Do** enforce `The Rationed Gold Rule`: keep `#e09f3e` strictly for primary CTAs, text selection, carets, and active borders.
- **Do** frame official *Deltarune* media inside `aspect-video` dark wells (`#0d1018`) using `object-contain` when native artwork aspect ratios differ from `16:9`.
- **Do** render every Cypher relationship name, Bolt URI, count, and pipeline duration in `JetBrains Mono` with `.tabular-nums`.
- **Do** maintain single-line button labels (`white-space: nowrap`) and concise input placeholders that fit comfortably inside `390px` mobile widths.

### Don't:
- **Don't** add glowing neon purple shadows, blurry radial mesh gradients, or rounded sub-cards nested inside `.codex-tablet` panels (use `1px` `divide-y`/`divide-x` rules instead).
- **Don't** wrap text headlines in decorative uppercase pill kickers or eyebrows above headings.
- **Don't** crop pixel-art HUD screenshots (`KRIS / SUSIE / RALSEI` bars) or repeat the same screenshot across multiple landing sections.
- **Don't** render fake counts, simulated Neo4j statuses, or expose database credentials in frontend components.
