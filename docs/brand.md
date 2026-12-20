# NorthVision Traffic — Brand & Design System

Clean, minimal, professional. One identity everywhere: **True North navy
+ gold**, a compass fused with a camera lens, generous whitespace, no
clutter. The dashboard (`src/northvision_traffic/dashboard.py`) is the
reference implementation; its CSS custom properties are the tokens.

## Logo

- `assets/logo.svg` — primary compass-camera mark (256×256 viewBox 64).
  North point in gold, other points steel blue, lens ring in ink with a
  gold aperture and a highlight dot. Use on navy/deep backgrounds.
- `assets/favicon.svg` — simplified mark on a rounded navy tile, legible
  at 16px. Use as browser/app icon.
- `assets/banner.svg` — 1200×320 README/social banner: logo left,
  detection boxes centre, wordmark right.
- Clear space: keep at least ¼ of the mark's width empty on all sides.
  Minimum size 24px (logo), 16px (favicon). Never recolour the north
  point, stretch, add shadows, or place on busy photos.

## Colour tokens

| Token | Value | Use |
|---|---|---|
| `--nv-navy` | `#0b1f3a` | brand navy, logo disc, text on gold |
| `--nv-deep` | `#071528` | page background base |
| `--nv-panel` | `#10264a` | card gradient start |
| `--nv-panel-2` | `#0d2040` | card gradient end, inputs, tiles |
| `--nv-gold` | `#c9a227` | primary accent, headings, KPI values |
| `--nv-ink` | `#f4f1e6` | primary text on dark |
| `--nv-muted` | `#9db2d0` | secondary text, labels |
| `--nv-line` | `#274574` | borders, dividers |
| `--nv-ok` | `#3ecf8e` | online / approved |
| `--nv-warn` | `#e8a13a` | warning / pending review |
| `--nv-danger` | `#e5534b` | offline / critical / rejected |
| `--nv-info` | `#5aa9e6` | info events, secondary chart |

Rules: gold is an accent, never a background for body text. Status
colours always pair with a text label (never colour alone). Ink on navy
and navy on gold are the two approved high-contrast pairings.

## Typography

- UI: system stack — `system-ui, -apple-system, 'Segoe UI', Roboto,
  sans-serif` (zero webfont downloads, works offline).
- Mono (ids, URLs): `ui-monospace, SFMono-Regular, Consolas, monospace`.
- Scale: H1 30px/700 gold · H2 17px/700 gold uppercase, 0.6px tracking ·
  H3 14px/700 ink · body 14–15px · muted/meta 13px · KPI value 34px/800.
- Bengali text uses the same stack (system Bengali fallback); never
  embed a font file.

## Spacing, shape, elevation

- Spacing scale: 4 / 8 / 12 / 16 / 22px (`--nv-space-1..5`). Section gap
  16px, card padding 16px, page padding 22px.
- Radius: cards 16px, tiles/feed/cases 12–14px, inputs 10px, pills 999px.
- One shadow only: `0 10px 28px rgba(0,0,0,.35)` on cards. No glows,
  no gradients except the page backdrop and card panel gradient.

## Components (dashboard CSS)

- `.card` — panel surface; every section is one card, one H2, no nested
  cards. `.kpi` — label / gold value / sub-caption.
- `.tile` — camera tile: viewport strip (status dot, camera id, LIVE),
  name + status badge, masked stream URL, stats row, last event.
- `.btn` gold primary, `.btn-ghost` outline; disabled state is visibly
  muted (case Approve/Reject stay disabled — human officer gate).
- `.badge` gold filled (header pending count); `.badge-outline` status /
  severity pills coloured via `--badge`.
- `.toolbar` — search + severity/status/camera filters + shown count.
- `.feed-item`, `.case` — event feed rows and review-queue cards
  (gold left rule). Focus-visible: 2px gold outline everywhere.

## Layout & responsiveness

- Two columns (content 1.55fr / feed+queue 1fr) collapsing to one
  column under 980px. Camera grid `auto-fill minmax(240px,1fr)`, KPI
  row `auto-fit minmax(180px,1fr)`. No horizontal scroll at 360px.
- Unique NorthVision touches, kept subtle: compass logo in header,
  dashed gold detection-frame inset on camera viewports, stylised
  offline map with status pins, gold north-point motif. Nothing moves
  except filter show/hide; no animation clutter.

## Voice

Short, factual, operator-grade. "Case draft pending human review" —
never "fine issued". Synthetic/demo data is always labelled as such.
