# Hearthlight

A little cottage studio where Pip, a small procedural agent, paints pictures and writes poems. Vanilla HTML/CSS/ES modules with Canvas 2D; no build step and no runtime dependencies.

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
- **`styles.css`** — two complete theme token sets (`data-theme="day"` / `"night"`), container-query-scaled scene (`cqw` units), animations, responsive layout.
- **`app.js`** — UI state, scrapbook persistence, prompt composer, scene greetings, copy/download, clipboard, theme toggle. Exposes `window.__hearthlight` for browser tests.
- **`lib/core.js`** — FNV hash, seeded `mulberry32` PRNG, prompt-to-scene keyword scoring.
- **`lib/piece.js`** — prompt cleaning, deterministic `composePiece(prompt, nonce, options)` → `{ id, prompt, seed, scene, paletteIndex, title, poem }`.
- **`lib/poems.js`** — handwritten poem pools per scene (titles, 4 opening quatrains, closing quatrains, couplets, signatures) and `generatePoem`.
- **`lib/art.js`** — two palettes per scene, Canvas 2D painter for all six scenes, prompt-aware extras (rainbow, cat), paper texture/vignette, signature.

### Content model

- A piece's randomness comes only from `hashString(prompt + '|' + nonce)`; `paletteIndex` chooses half of the scene's palette set.
- Poems pick whole stanzas rather than individual lines, so any combination rhymes and scans.
- Art is always re-rendered from the stored piece (`seed`, `scene`, `paletteIndex`, `prompt`); only compact JSON is saved to `localStorage`, never data URLs.

## Testing

```bash
npm test                                       # 25 unit tests, no browser needed
node server.mjs &
google-chrome --headless=new --no-sandbox \
  --remote-debugging-port=9222 \
  --user-data-dir=/tmp/hearth-chrome about:blank &
APP_URL=http://localhost:5123/ node tests/interaction.check.mjs
```

`tests/interaction.check.mjs` drives local Chrome over CDP (no Playwright download): creating a piece, keep/unkeep, theme toggle, scrapbook open/remove/clear/restore, copy poem, reload persistence, and mobile overflow checks. It only talks to `localhost`. Both suites are offline.

Docs: [`docs/index.md`](docs/index.md).
