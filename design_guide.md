# Design System Guide

> Extracted from the Omnipure Admin Portal implementation.  
> Purpose: reproduce this premium admin visual language in another product (e.g. SupplyMind) without copying business logic.  
> Scope: visual design only. Values below are taken from source where possible; approximations are labelled.

---

## A. Design identity

### Overall visual direction

Light, glass-soft admin dashboard. White and near-white surfaces sit on a cool neutral canvas (`#F4F6F8` / gray-50). Brand blue (`#0006B2`) and warm tan accent (`#D2B48C`) create a dual-tone identity. Surfaces use translucency (`bg-white/70`, `backdrop-blur-*`), soft borders (`border-gray-200/35`–`/60`), and restrained shadows rather than heavy cards or dark chrome.

### Design philosophy

1. **Quiet premium** — polish comes from material treatment (blur, soft shadow, hairline borders), not from loud colour blocks.
2. **Operational clarity** — dense data stays readable: uppercase micro-labels, mono for IDs/numbers, generous row padding.
3. **Brand as signal** — primary blue marks active nav, CTAs, focus rings, and chart strokes; tan marks secondary badges and brand wordmark halves.
4. **Motion as hierarchy** — staggered `fadeInUp`, hover lift, and active scale feedback reinforce structure without gimmicks.

### What makes it distinctive

- Dual brand lockup: blue + tan wordmark (not a single accent colour).
- Frosted glass panels (`white/70` + `backdrop-blur-lg`) over subtle mesh/ambient glows on hero pages.
- Active sidebar items as solid primary pills with soft coloured shadow (`shadow-primary/20`).
- KPI cards with icon wells, trend pills, mono metrics, and a coloured bottom accent line on hover.
- Form labels as `10px` bold uppercase with wide tracking (`tracking-widest` / `tracking-[0.15em]`–`[0.22em]`).
- Modals as portaled overlays with `bg-black/60` + blur, `rounded-2xl` white sheets, coloured header bars.

### Simplicity vs density

Page chrome stays airy (large titles, section gaps of `space-y-8`–`space-y-10`). Tables and filters carry density. Empty/loading states use centred icon + bold title + muted subtitle rather than empty grey boxes only.

### Visual hierarchy

1. Page icon tile (primary gradient square, optional tan sparkle badge) + eyebrow + H1.
2. Toolbar (search + filters + primary CTA).
3. Section cards / KPI grid / charts.
4. Tables and secondary lists.
5. Footer / pagination.

### What feels premium

- Layered depth (ambient blobs + mesh + frosted cards).
- Consistent radius language (`rounded-xl` / `rounded-2xl`).
- Soft focus rings (`ring-primary/15`–`/30`) instead of harsh outlines.
- Micro-interactions: `hover:scale-[1.03]`, `active:scale-95`, translate-y on KPI hover.
- Typography contrast: extrabold titles vs medium muted body vs mono metrics.

---

## B. Colour system

### Actual brand tokens (`:root` in `app/globals.css`)

| Token | Value | Role |
|---|---|---|
| `--primary` | `#0006B2` | Brand blue — CTAs, active nav, links, chart stroke |
| `--primary-hover` | `#00058A` | Darker blue for hover text/surfaces |
| `--primary-light` / `--primary-25` | `#eef0ff` | Soft blue wash / icon wells |
| `--primary-600` | `#00049E` | Mid primary |
| `--primary-800` | `#00036B` | Deep primary |
| `--accent` | `#D2B48C` | Warm tan — wordmark half, sparkle badges |
| `--accent-hover` | `#b8986c` | Darker tan |
| `--accent-light` | `#f5efe6` | Soft tan wash |
| `--card-1` | `#0006B2` | KPI / accent card colour 1 |
| `--card-2` | `#D2B48C` | Card colour 2 |
| `--card-3` | `#2D0573` | Deep purple card accent |
| `--card-4` | `#555555` | Neutral card accent |
| `--bg-neutral` | `#F4F6F8` | App body background |
| `--sec` / `--gen` | `#10b981` | Success / positive emerald |

### Semantic status colours (implemented)

| Token | Value | Use |
|---|---|---|
| `--green-primary` | `#ecfdf5` | Success background |
| `--green-text` | `#059669` | Success text |
| `--red-primary` | `#fef2f2` | Danger / error background |
| `--red-text` / `--red-secondary` | `#dc2626` | Danger text |
| `--blue-primary` | `#eff6ff` | Info background |
| `--blue-text` / `--blue-secondary` | `#2563eb` | Info text |
| `--yellow-primary` | `#fefce8` | Warning background |
| `--yellow-text` | `#ca8a04` | Warning text |
| `--destructive` | `oklch(0.577 0.245 27.325)` | Destructive UI (shadcn layer) |

### Surfaces, text, borders

| Token | Value | Use |
|---|---|---|
| `--background` | `oklch(1 0 0)` ≈ `#ffffff` | Base white |
| `--foreground` | `oklch(0.145 0 0)` ≈ near-black | Default ink |
| `--card` | white | Card surface |
| `--border` | `#e5e7eb` | Default border (gray-200) |
| `--input` | `#f3f4f6` | Input fill (gray-100) |
| `--muted` | `oklch(0.97 0 0)` | Muted surface |
| `--muted-foreground` | `oklch(0.556 0 0)` | Muted text |
| `--secondary` | `oklch(0.97 0 0)` | Secondary surface |

### Chart palette

| Token | Value |
|---|---|
| `--chart-1` | `#0006B2` |
| `--chart-2` | `#D2B48C` |
| `--chart-3` | `#10b981` |
| `--chart-4` | `#8b5cf6` |
| `--chart-5` | `#f43f5e` |

### Observed utility colours (Tailwind classes in UI)

- Text: `text-gray-900` (titles), `text-gray-700` / `text-gray-600` (body), `text-gray-500` / `text-gray-400` (meta/labels).
- Trend up: `text-emerald-700` + `bg-emerald-50/80` + `border-emerald-200/40`.
- Trend down: `text-rose-700` + `bg-rose-50/80` + `border-rose-200/40`.
- Delete CTA: `bg-red-600` → `hover:bg-red-700`.
- Live pulse: `bg-emerald-500` with ping ring.
- KPI accent variants observed: blue-600, amber-600, primary, purple-600 (per metric type).

### Dark mode

`.dark` tokens exist in `globals.css` (inverted neutrals). The shipped admin shell is **light-first**; reproduce the light system unless explicitly building dark mode.

---

## C. Typography

### Font families (loaded in `app/layout.tsx`)

| Role | Family | CSS variable | Tailwind usage |
|---|---|---|---|
| Primary UI | **Mulish** | `--font-mulish` | `font-primary` (body default) |
| Headings / secondary | **Inter** | `--font-inter` | `font-secondary` (h1 base rule) |
| Available | Geist Sans / Geist Mono / Poppins | `--font-geist-sans`, `--font-geist-mono`, `--font-poppins` | Mono used for metrics/IDs via `font-mono` |

Weights loaded for Mulish, Inter, Poppins: 300–900.

### Base rules (`@layer base`)

- `body`: `font-primary`, `text-gray-700`, `leading-relaxed`, `bg-bg-neutral`.
- `h1`: `font-secondary font-bold tracking-tight text-gray-900`.
- Antialiased rendering on `html` / body.

### Hierarchy (observed)

| Level | Typical classes | Notes |
|---|---|---|
| Page eyebrow | `text-[10px]`–`text-[11px] font-bold uppercase tracking-[0.22em] text-primary/80` | Brand context line |
| Page H1 | `text-3xl`–`text-4xl` / `lg:text-[2.35rem] font-extrabold tracking-tight text-gray-900` | Hero title |
| Section H3 | `text-lg font-bold tracking-tight text-gray-900` | Card/chart headers |
| Global CSS h2 | `text-2xl font-bold tracking-tight` | Utility heading |
| Global CSS h3 | `text-base font-semibold` | |
| Global CSS h4 | `text-sm font-semibold text-gray-800` | |
| Body / subtitle | `text-sm`–`text-base font-medium text-gray-500` | Supporting copy |
| Form labels | `text-[10px] font-bold text-gray-400|455 uppercase tracking-widest` | Signature micro-label |
| Table headers | `text-[10px] font-bold text-gray-400 uppercase tracking-widest` | |
| KPI label | `text-[10px] font-bold uppercase tracking-widest text-gray-400` | Under metric |
| KPI / clock value | `font-mono text-3xl`–`lg:text-[2.2rem] font-bold tracking-tight tabular-nums` | Numeric emphasis |
| IDs / refs | `font-mono text-xs font-bold` | |
| Badges / chips | `text-[10px]`–`text-xs font-bold|semibold` | Often uppercase |
| Sidebar group label | `text-[10px] font-bold text-gray-400 uppercase tracking-[0.15em]` | |
| Sidebar item | `text-sm font-semibold` | |

### How typography contributes

Uppercase micro-labels + wide tracking create “instrument panel” structure. Extrabold titles + muted medium subtitles create calm hierarchy. Mono numerals make KPIs feel precise and operational.

---

## D. Spacing and layout

### Spacing scale (Tailwind — observed usage)

Common gaps: `gap-1.5`, `gap-2`, `gap-3`, `gap-4`, `gap-5`, `gap-6`, `space-y-5`, `space-y-8`, `space-y-10`.  
Padding rhythm: `p-3`–`p-4` (controls), `p-5`–`p-6` / `lg:p-7` (cards), `p-6 lg:p-8` (pages).

### Shell dimensions (implemented)

| Element | Value |
|---|---|
| Sidebar open (desktop `lg+`) | `240px` |
| Sidebar open (tablet `md`–`lg`) | `200px` |
| Sidebar collapsed | `72px` |
| Mobile drawer | `280px` |
| Header height | `60px` mobile / `68px` `md+` |
| Content max width | `max-w-[1600px]` |
| Main padding | `px-4 md:px-6 lg:px-8` + `py-4 md:py-6` (layout); many pages add `p-6 lg:p-8` |
| Content → sidebar margin | Dynamic `marginLeft` matching sidebar width; `transition-all duration-300` |
| Mobile breakpoint (hook) | `< 768px` (`hooks/use-mobile.ts`) |
| Tablet band | `768px`–`1023px` |
| Desktop | `≥ 1024px` (`lg`) |

### Border radii

| Token / class | Value / use |
|---|---|
| `--radius` | `0.75rem` (12px) |
| `--radius-sm` | `calc(0.75rem - 4px)` |
| `--radius-md` | `calc(0.75rem - 2px)` |
| `--radius-lg` | `0.75rem` |
| `--radius-xl` | `calc(0.75rem + 4px)` |
| Observed UI | `rounded-xl` (inputs, buttons, search), `rounded-2xl` (cards, modals, tables, selects), `rounded-full` (pills, badges, avatar) |

### Shadows (CSS variables)

```css
--shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.05);
--shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.07), 0 2px 4px -2px rgb(0 0 0 / 0.05);
--shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.08), 0 4px 6px -4px rgb(0 0 0 / 0.05);
--shadow-xl: 0 20px 25px -5px rgb(0 0 0 / 0.1), 0 8px 10px -6px rgb(0 0 0 / 0.05);
```

**Observed soft card shadow (KPI / charts):**  
`0 4px 20px -2px rgba(0,0,0,0.02), 0 2px 6px -1px rgba(0,0,0,0.01)`  
**Hover lift shadow (example):**  
`0 12px 30px -4px {tint}, 0 4px 12px -2px rgba(0,0,0,0.02)`  
**Sidebar edge:**  
`4px 0 24px rgba(0,0,0,0.02), 1px 0 0 0 rgba(0,0,0,0.04)`

### Grid patterns

- KPI: `grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6`
- Charts: `grid-cols-1 gap-6 lg:grid-cols-5` (trend often `col-span-3`, secondary `col-span-2` — verify per chart component)
- Filter panels: `grid-cols-1 sm:grid-cols-2 gap-4`
- Utility class `.grid4`: `grid grid-cols-4 gap-4`

### Scrollbars

Global: 6×6px, gray track/thumb. `.custom-scrollbar`: 4px, transparent track, light gray thumb (sidebar, tables, menus).

---

## E. Component design system

### Buttons

**Primary CTA (page actions)**  
`rounded-xl bg-linear-to-r from-primary via-primary/95 to-primary/85 text-white font-bold py-3 px-6 shadow-lg shadow-primary/20 hover:shadow-xl hover:scale-[1.03] active:scale-95`

**Primary utility (`.btn-primary`)**  
`bg-primary text-white px-5 py-2.5 rounded-lg font-semibold hover:opacity-90 shadow-sm focus:ring-2 focus:ring-primary/30`

**Secondary (`.btn-secondary`)**  
White, gray text, `border-gray-300`, hover gray-50.

**Danger outline (`.btn-danger`)**  
White + `text-red-600` + `border-red-200` → `hover:bg-red-50`.

**Destructive solid (dialogs)**  
`bg-red-600 hover:bg-red-700 text-white rounded-xl font-bold`

**Ghost / icon buttons**  
`rounded-xl border border-gray-200 bg-white shadow-sm hover:border-primary/45 hover:bg-primary/5 hover:text-primary active:scale-95`

**Filter toggle**  
Inactive: frosted white + gray border. Active: solid primary + white text + “Active” pill.

**shadcn `Button`** (`components/ui/button.tsx`): CVA variants `default|destructive|outline|secondary|ghost|link`; sizes `default|sm|lg|icon*`. Used alongside bespoke admin buttons.

### Icon buttons

Square/rounded-xl (~`size-9`), light border, hover to primary tint. Tooltips often dark (`bg-gray-900`) or custom floating labels.

### Cards

1. **Utility `.card-w` / `.section-card`**: white, `rounded-xl`, border gray-100, soft shadow; section card uses `p-6`.
2. **Premium frosted card** (dashboard / lists): `rounded-2xl border border-gray-200/35–60 bg-white/70 backdrop-blur-lg` + soft shadow; optional top accent bar `h-[3px] bg-linear-to-r from-primary…`.
3. **shadcn Card**: `rounded-xl border py-6 shadow-sm`.

### KPI cards (signature)

- Grid of 4 on large screens.
- Icon well `w-12 h-12 rounded-xl` with tinted gradient background + border.
- Trend pill (emerald/rose).
- Mono large value + uppercase micro label.
- Hover: lift `-4px`, coloured shadow, shimmer gradient, bottom accent line opacity 100%.
- Staggered entrance animation.

### Tables

- Wrapper: frosted `rounded-2xl` with header strip `bg-linear-to-r from-gray-50/50 via-white to-transparent`.
- Count badge: `bg-primary/10 text-primary rounded-full`.
- `thead`: uppercase 10px bold gray-400, `px-5 py-3.5`.
- Rows: `hover:bg-primary/[0.015]`, divide gray-100/60, optional row click → detail modal.
- Global table CSS also defines denser defaults (`py-4`, gray-50/80 header) — list pages often override with the frosted pattern above.

### Inputs

**Admin forms (modals / pages)**  
`w-full border border-gray-200 p-3 rounded-xl` (often `rounded-2xl` on selects)  
`focus:ring-4 focus:ring-primary/[0.03] focus:border-primary/45 bg-white font-semibold text-sm`  
Labels: 10px uppercase tracking-widest.

**Utility `.input`**  
`bg-gray-50 rounded-lg border-gray-200 focus:ring-primary/20 focus:bg-white`.

**Search (list pages)**  
`bg-white/70 border-gray-200/60 py-3.5 pl-12 rounded-xl focus:ring-4 focus:ring-primary/[0.03]`.

**Topbar search**  
`rounded-xl bg-gray-50/90 border-gray-200/90 focus:ring-primary/15` + keyboard kbd chip.

### Selects / dropdowns

**`SelectDropdown`**: trigger `rounded-2xl border px-4 py-3 font-semibold`; open → `border-primary ring-2 ring-primary/20`; portal menu `rounded-2xl shadow-xl`; selected row `bg-primary/5 text-primary` + check icon.

Native `<select>` in charts/pagination: compact `rounded-xl`, bold xs text, light border.

### Search fields

Left Lucide `Search` icon; icon turns primary on focus/query. Optional right-side `⌘K` / `Ctrl K` hint.

### Tabs

Utility `.tab` / `.activeTab`: pill tabs; active = white + shadow + border.

### Badges / status

`.badge`: `inline-flex gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold`.  
Status chips use semantic soft backgrounds (green/red/blue/yellow tokens).  
Live ops: pinging emerald dot inside a pill.

### Modals / dialogs

**Create/Edit pattern** (entity forms):

- Portal, `z-[9999]`, overlay `bg-black/60 backdrop-blur-md`.
- Sheet: `max-w-md rounded-2xl border-gray-200/50 shadow-2xl max-h-[85vh]`.
- Sticky coloured header (`bg-primary` or accent like rose for some modules) with white title + icon tile `w-11 h-11 rounded-xl bg-white/10`.
- Body: `from-gray-50/30 to-white p-6 space-y-5`.
- Footer: Cancel outline + gradient primary submit; loading = `Loader2` spin.

**Confirm delete** (`ConfirmDeleteDialog`): smaller `max-w-sm`, no coloured header; red confirm button; `z-[10000]`.

**Utility `.modal-overlay` / `.modal-content`**: `bg-black/50`, `rounded-2xl`, `modalSlideIn` animation.

### Tooltips

Radix tooltips: dark `bg-gray-900 border-gray-700 shadow-xl` for collapsed sidebar labels.

### Navigation items

- Inactive: `text-gray-600`, hover `bg-primary/5`, `text-primary`, slight `translate-x-1.5`.
- Active: `bg-primary text-white shadow-lg shadow-primary/20 font-bold`, icon glow.
- `rounded-xl`, `px-3.5 py-2.5`, icon size 20.

### Page headers

Icon tile `size-14 rounded-2xl` primary gradient + `shadow-xl shadow-primary/25 ring-2 ring-primary/15`, optional tan sparkle badge. Eyebrow + H1 + subtitle. Optional right-side CTA or “ops watch” clock card.

### Charts

Recharts area charts: primary stroke `#0006B2`, gradient fill fading to transparent, dashed cursor, dark translucent tooltip, soft grid `#f3f4f6`, no axis lines. Card chrome matches frosted panels with top primary bar.

### Filters

Collapsible panel: frosted `rounded-2xl p-5`; filter button morphs to primary when open.

### Empty / loading / error

- Loading: centred `Loader2` primary spin + bold title + muted subtitle; or pulse skeleton cards matching final geometry.
- Empty: centred bold “No … found” (sometimes with icon circle).
- Errors: Sonner toasts (`richColors`, top-right); inline toast messages on failed fetches.
- Search empty: icon circle + “No results found” + hint.

---

## F. Dashboard composition

### Shell

```
┌──────── Sidebar (fixed) ────────┬──────── Main column ─────────────┐
│ Logo / brand                     │ Sticky header (search, notifs)   │
│ Grouped nav                      │─────────────────────────────────│
│ Footer brand chip                │ Main (scroll)                    │
│                                  │ Footer                           │
└──────────────────────────────────┴─────────────────────────────────┘
```

- Sidebar: frosted white `bg-white/85 backdrop-blur-md`, right hairline border, collapse toggle floating on edge.
- Header: `bg-white/95 backdrop-blur-xl`, height 60–68px, top primary hairline gradient.
- Main: gray-50 / page-specific gradient mesh.

### Dashboard page rhythm

1. Ambient mesh + primary/tan/emerald blur orbs.
2. Header block (greeting, country chips, live ops, clock card, sync control).
3. KPI grid.
4. Charts row (wide trend + secondary growth).
5. Recent activity tables/lists.

### Practical layout example (framework-agnostic)

```
Page (max-width 1600, padding 24–32)
  HeaderRow (icon + titles | status/actions)
  KPIGrid (1 / 2 / 4 columns)
  ChartGrid (3+2 on large)
  ActivitySections (stacked cards)
```

### List page rhythm

```
Header (icon + title + primary Add)
SearchRow (search | Filters toggle)
[FilterPanel]
TableCard (title + count | table | empty/loading)
PaginationCard
```

---

## G. Responsive design

| Viewport | Behaviour |
|---|---|
| **Desktop ≥1024** | Sidebar 240/72; hover-expand when collapsed; content margin tracks width |
| **Tablet 768–1023** | Sidebar 200/72; same collapse pattern |
| **Mobile &lt;768** | Sidebar becomes Sheet drawer 280px; hamburger in header; content margin 0; search placeholder shortened |

- Grids collapse: 4 → 2 → 1 for KPIs; charts stack.
- Tables: horizontal scroll in `overflow-x-auto` wrappers — do not crush columns.
- Pagination: stacks vertically on small screens (`flex-col sm:flex-row`).
- Header actions: some icon buttons `hidden` until `sm`.

---

## H. Interaction and motion

### States

- **Hover**: border → primary tint; soft bg `primary/5`; scale 1.01–1.05; shadow deepen; KPI lift.
- **Focus**: `outline-primary` globally; controls use `ring-2`/`ring-4` at `primary/15`–`/30`.
- **Active**: `scale-95` / `scale-[0.99]` on press.
- **Disabled**: `opacity-40`–`70`, `cursor-not-allowed`.

### Transitions

Default control transitions: `duration-200`–`300`. Sidebar width: `duration-300 ease-out`. Charts/cards: `duration-350`.

### Animations (defined in `globals.css`)

| Class / keyframe | Effect |
|---|---|
| `fadeInUp` / `.animate-fade-in-up` | Enter from below |
| `fadeIn` / `.animate-fade-in` | Opacity in |
| `slideInRight` | Enter from right |
| `scaleIn` / `.animate-scale-in` | Modal scale |
| `modalSlideIn` | Modal enter |
| `shimmer` | KPI hover sheen |
| Delay helpers | `.animate-delay-100` … `400` |

Stagger pattern: `animationDelay: index * 0.05s`–`0.08s` with initial `opacity: 0`.

### Modal behaviour

Click overlay to close (unless confirming). Body scroll locked while open (`document.body.style.overflow`). Escape closes dropdowns.

### Feedback

Sonner toasts for success/error/loading. Inline spinners on buttons (`Loader2`). Skeleton pulse blocks for dashboard cards/charts.

---

## I. Design implementation conventions

### CSS architecture

- **Tailwind CSS v4** via `@import "tailwindcss"` + `@theme inline` mapping CSS variables to colour/font tokens.
- **Global utilities** in `app/globals.css` (`.topbar`, `.btn-*`, `.table-container`, animations).
- **shadcn/ui primitives** under `components/ui/*` (button, card, input, sheet, tooltip, skeleton, etc.).
- **Admin-specific composites** in `components/` and `app/admin/**`.
- Class merging via `cn()` (`clsx` + `tailwind-merge` pattern in `lib/utils`).

### Naming / patterns

- Prefer token colours (`bg-primary`, `text-primary`) over hard-coded hex **except** brand dual-tone wordmark and chart SVG stops (often `#0006B2`, `#D2B48C`).
- Frosted surfaces: `bg-white/70` + `backdrop-blur-lg` + translucent borders.
- Gradients use Tailwind v4 `bg-linear-to-*` (equivalent to classic `bg-gradient-to-*`).
- Icons: **lucide-react**, stroke ~2.25–2.5 for emphasis icons; sizes 11–28 depending on context.
- Portals for modals/menus to escape overflow/stacking contexts.
- Toasts: `sonner` with `richColors`.

### Reproducing without this stack

Map tokens to CSS variables; implement layout shell; recreate class patterns as CSS modules or another utility framework. Priority order: colour tokens → typography hierarchy → shell geometry → frosted card language → form/modal patterns → motion.

---

## J. Reusable design recipes

### 1. Build a page like this admin shell

1. Fixed left nav (frosted white, 240px).
2. Sticky frosted header with search.
3. Main on `#F4F6F8` / soft gradient, `max-width: 1600px`, padding 24–32px.
4. Page header: primary icon tile + eyebrow + H1 + subtitle + optional CTA.
5. Content sections with `space-y-8`.

### 2. Matching sidebar

- Logo + dual-colour wordmark when expanded.
- Section labels: 10px bold uppercase wide tracking gray-400.
- Items: rounded-xl; active = solid primary + white + soft primary shadow.
- Collapse to 72px icon rail with dark tooltips.
- Bottom brand chip: soft primary→tan gradient pill.

### 3. Matching KPI section

- 4-column responsive grid, gap 24px.
- Frosted card, padding 24–28px, radius 16px.
- Icon well + trend pill on top row; mono metric + micro label below.
- Hover: translateY(-4px), tinted shadow, bottom 3px accent.

### 4. Matching tables

- Outer frosted rounded-2xl card.
- Header band with title + primary count pill.
- Uppercase 10px column headers.
- Comfortable `px-5 py-4` cells; mono for IDs.
- Row hover: barely-there primary wash; optional click-through.

### 5. Premium data cards / chart panels

- Same frosted recipe.
- Optional 3px primary gradient top bar.
- Header: eyebrow + title + muted description + compact filter control.
- Chart: brand stroke, soft fill, minimal axes.

### 6. Forms

- Labels: uppercase micro.
- Fields: rounded-xl/2xl, semibold text, soft primary focus ring.
- Selects: custom portal dropdown matching `SelectDropdown`.
- Actions: Cancel outline + gradient primary submit full-width pair.

### 7. Detail / edit screens

Prefer modal sheets over full-page forms for CRUD (coloured sticky header, scrollable body, dual footer buttons). Read-only context fields as gray-50 filled blocks.

### 8. Settings-like screens

Reuse page header + section cards (`.section-card` / frosted). Group fields with `space-y-5`. Keep primary save CTA consistent with list-page Add buttons.

### 9. Ambient dashboard backdrop (optional hero pages)

```
background: linear-gradient(to bottom, gray-50/90, white, #f4f6fb);
+ CSS grid mesh at ~32px with very low opacity
+ large blurred circles: primary/8, accent/15, emerald/4
```

---

## K. Design rules for future projects

### DO

- Keep primary `#0006B2` and accent `#D2B48C` as the dual brand pair (or remap both deliberately as a set).
- Use cool neutral canvas `#F4F6F8`, not pure gray-100 walls.
- Prefer frosted white panels and soft shadows over heavy bordered boxes.
- Use uppercase micro-labels for forms, tables, and section eyebrows.
- Use mono for KPIs, clocks, and entity IDs.
- Keep radii at xl/2xl for surfaces; full pills for chips.
- Provide hover + focus + active feedback on interactive controls.
- Lock body scroll when modals open; portal overlays.
- Stagger list/KPI entrance lightly; keep durations ~200–600ms.
- Preserve sidebar geometry (240 / 72 / mobile drawer).

### DON’T

- Don’t switch to flat purple-on-white generic SaaS themes or dark-first admin skins.
- Don’t use harsh drop shadows or thick black borders.
- Don’t put dense stats in the page header; keep header for title + one CTA cluster.
- Don’t mix random radius scales (e.g. sharp 4px cards with 24px buttons).
- Don’t hardcode conflicting accent colours for primary actions (always brand blue).
- Don’t omit focus rings — accessibility is part of the polish.
- Don’t invent new KPI card metaphors (glass + icon well + mono value is the language).
- Don’t copy domain copy/brand names into SupplyMind — copy **patterns**, replace product naming.

---

## L. Reference component inventory

| Component | Path | Demonstrates | Reuse |
|---|---|---|---|
| Global tokens & utilities | `app/globals.css` | Colours, shadows, tables, buttons, animations | **Reusable** (port tokens) |
| Root fonts | `app/layout.tsx` | Mulish / Inter / mono loading | Reusable pattern |
| Admin shell | `app/admin/layout.tsx` | Sidebar + sticky header + main + footer | Layout recipe |
| Sidebar | `components/Sidebar.tsx` | Nav groups, active states, collapse, mobile sheet | Highly reusable UI |
| Sidebar layout margin | `components/SidebarLayout.tsx` | Content offset sync | Reusable |
| Sidebar context | `components/SidebarContext.tsx` | Mobile open state | Reusable |
| Top search header | `app/Searchbar.tsx` | Search, kbd hint, user menu, frosted header | Reusable pattern (strip domain search) |
| Footer | `components/Footer.tsx` | Quiet footer bar | Reusable structure |
| Select dropdown | `components/SelectDropdown.tsx` | Portal select styling | **Reusable** |
| Pagination | `components/Pagination.tsx` | Results bar + page controls | **Reusable** |
| Confirm delete | `components/ConfirmDeleteDialog.tsx` | Danger dialog | **Reusable** |
| UI Button | `components/ui/button.tsx` | CVA button variants | Reusable |
| UI Card | `components/ui/card.tsx` | Basic card primitive | Reusable |
| UI Input | `components/ui/input.tsx` | Base input | Reusable |
| UI Sheet | `components/ui/sheet.tsx` | Mobile drawer | Reusable |
| UI Tooltip | `components/ui/tooltip.tsx` | Dark tooltips | Reusable |
| Dashboard page | `app/admin/dashboard/page.tsx` | Ambient backdrop, header, composition | Page-specific; pattern reusable |
| KPI Cards | `app/admin/dashboard/components/Cards.tsx` | Premium KPI language | Pattern reusable |
| Activity chart | `app/admin/dashboard/charts/DailyTrend.tsx` | Chart card + Recharts styling | Pattern reusable |
| Revenue chart | `app/admin/dashboard/charts/RevenueGrowth.tsx` | Secondary chart panel | Pattern reusable |
| Recent lists | `app/admin/dashboard/components/RecentOrders.tsx`, `RecentBookings.tsx` | Activity tables | Pattern reusable |
| List page example | `app/admin/serviceManagement/page.tsx` | Header, filters, table, pagination | Strong list-page recipe |
| Create modal example | `app/admin/serviceManagement/popups/CreateService.tsx` | Form modal language | Pattern reusable |
| Edit modal example | `app/admin/serviceManagement/popups/serviceDetails.tsx` | Edit load + form | Pattern reusable |
| Mobile breakpoint | `hooks/use-mobile.ts` | 768px mobile detection | Reusable |

---

## Portability notes

| Aspect | Portable directly | Needs adaptation |
|---|---|---|
| Colour CSS variables | Yes | Remap brand name only if SupplyMind uses different brand hues |
| Typography roles | Yes | Load Mulish + Inter (or licensed equivalents) |
| Shell geometry | Yes | Any framework |
| Frosted card / table / form recipes | Yes as CSS | Class names are Tailwind-specific |
| Lucide icons | Yes if dependency allowed | Or equivalent icon set at same sizes |
| Recharts styling | Values yes | Chart library optional |
| shadcn primitives | Optional | Recreate visually if not using Radix/shadcn |
| Domain entities, APIs, role gates | **No** | SupplyMind data/models only |

---

## Unverified / approximate values

- Exact rendered px for some Tailwind fractional classes (`shadow-2xs`, `shadow-3xs`, `gray-150`, `gray-250`, `gray-455`) appear in JSX; they may be custom/extended or fall through — treat as **soft gray border/text intent**, prefer documented hex tokens and standard gray-200/400/500 when porting.
- `oklch(...)` neutrals converted to hex above are **approximations**.
- Dark-mode palette is implemented in CSS but not the primary shipped admin experience.
- Some modal headers use module-specific colours (e.g. rose for tasks) — brand-primary headers are the default recipe; coloured variants are local accents, not a second brand system.
- KPI `shadowGlow` rgba values are per-metric and include at least one legacy tint comment; use the card’s own accent colour for glow when porting.

---

## Document control

- **Source of truth inspected:** `app/globals.css`, `app/layout.tsx`, `app/admin/layout.tsx`, sidebar/header/dashboard/list/modal components listed above.
- **Deliverable:** this file only — no application behaviour or visual redesign was applied while authoring.
- **Target use:** give to an agent in SupplyMind to reproduce this premium admin visual language across platform-admin and related screens.
