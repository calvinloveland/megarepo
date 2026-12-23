# Hearthlight

A little cottage studio where Pip, a small procedural agent, paints pictures and writes poems. The studio's lighting, window landscape, page tint, and greeting follow the visitor's local clock and season. Vanilla HTML/CSS/ES modules with Canvas 2D; no build step and no runtime dependencies.

## Start

```bash
cd active/web-apps/hearthlight
node server.mjs
# → http://localhost:5123
```

Registered in `active/web-apps/launcher/apps.yaml` as `hearthlight` on port `5123`.

## Architecture

- **`server.mjs`** — minimal static file server (Node built-ins only; path traversal guarded).
- **`index.html`** — semantic page plus an inline SVG cottage scene (`#scene`): window, shelf, hearth, cat, easel, Pip, speech bubble.
- **`styles.css`** — two complete theme token sets (`day`/`night`), clock period and season overrides (`data-period`, `data-season`), seasonal page tints, container-query-scaled scene (`cqw` units), window weather, animations, responsive layout.
- **`app.js`** — UI state, scrapbook persistence, prompt composer, clock-driven theme/season sync (30 s tick + visibility change), manual theme override, scene greetings, copy/download, clipboard. Exposes `window.__hearthlight` for browser tests.
- **`lib/clock.js`** — local-time period + season mapping (`dawn`/`morning`/`afternoon`/`dusk`/`night`, four meteorological seasons), readable time labels, eyebrow copy, seasonal greetings.
- **`lib/core.js`** — FNV hash, seeded `mulberry32` PRNG, prompt-to-scene keyword scoring.
- **`lib/piece.js`** — prompt cleaning, deterministic `composePiece(prompt, nonce, options)` → `{ id, prompt, seed, scene, paletteIndex, title, poem }`.
- **`lib/poems.js`** — handwritten poem pools per scene (titles, 4 opening quatrains, closing quatrains, couplets, signatures) and `generatePoem`.
- **`lib/art.js`** — two palettes per scene, Canvas 2D painter for all six scenes, prompt-aware extras (rainbow, cat), paper texture/vignette, signature.

### Clock, season, and themes

- `getClockContext(date)` returns the current period and season plus labels, icon, theme (`day` for dawn/morning/afternoon, `night` for dusk/night), and time text. The head of `index.html` has a tiny synchronous boot script with the same boundaries so the first paint already has the right theme and season; keep them in sync.
- Day/night theme is auto-selected from the clock. Clicking the theme button is a manual override for the current page visit only (not persisted); clicking the clock chip or reloading restores the clock theme.
- `data-season` changes the window hills/tree colors, interior/outdoor particle layer (snow, petals, leaves, summer motes), and the page's background tint. `data-period` controls window sky, sun/moon opacity and low-sun position, stars, and beam color.
- Seasons use Northern Hemisphere meteorological months (Mar–May spring, Jun–Aug summer, Sep–Nov autumn, Dec–Feb winter) from the local `Date`.

### Content model

- A piece's randomness comes only from `hashString(prompt + '|' + nonce)`; `paletteIndex` chooses half of the scene's palette set.
- Poems pick whole stanzas rather than individual lines, so any combination rhymes and scans.
- Art is always re-rendered from the stored piece (`seed`, `scene`, `paletteIndex`, `prompt`); only compact JSON is saved to `localStorage`, never data URLs.

## Testing

```bash
npm test                                       # 31 unit tests, no browser needed
node server.mjs &
google-chrome --headless=new --no-sandbox \
  --remote-debugging-port=9222 \
  --user-data-dir=/tmp/hearth-chrome about:blank &
APP_URL=http://localhost:5123/ node tests/interaction.check.mjs
```

`tests/interaction.check.mjs` drives local Chrome over CDP (no Playwright download): clock-derived theme/season/period, manual override + clock-chip reset, creating a piece, keep/unkeep, scrapbook open/remove/clear/restore, copy poem, reload behavior, and mobile overflow checks. It only talks to `localhost`. Both suites are offline.

Docs: [`docs/index.md`](docs/index.md).
