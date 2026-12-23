# Hearthlight — Design & Architecture

![Hearthlight daylight studio](images/desktop.webp)

Hearthlight is a small, self-contained website: a cozy cottage studio where a little agent named **Pip** paints a picture and writes a poem for whatever mood you type in. It is deliberately not an LLM wrapper. Everything is generated locally in the browser from a prompt, a seed, a curated rhyme book, and a Canvas 2D painter—so it loads instantly, works offline, and never sends a word anywhere. The studio also follows the visitor's local clock: lighting, window weather, page tint, and Pip's small talk all match the hour and season.

The app is registered in the megarepo launcher as `hearthlight` on port **5123**.

## The experience

1. **The studio** — a cottage interior drawn with layered HTML/CSS and inline SVG: an arched window, painted shelf, hanging lamp, stone hearth with a copper kettle, sleeping cat, easel, and Pip (a round forest sprite in a paint-spattered smock). The scene sits at the center of the landing page beside the prompt composer. The window outside shows the visitor's season and time of day, and the header clock chip + eyebrow name it.
2. **The ask** — type a mood, a weather, or a small feeling and press **Ask Pip to make something**. Six one-click prompt chips cover the six painting scenes. Clicking the cottage makes Pip say hello.
3. **Making** — Pip's brush arm actually paints, the canvas pulses, the speech bubble narrates the work ("Mixing sky and kettle-steam…"), and the status line updates.
4. **Fresh from the easel** — the result appears as a framed painting and a paper poem pinned with tape. The painting on the cottage easel updates at the same time.
5. **The scrapbook** — three shelf favorites are included on first visit. Keeping the current piece adds it (with the poem) to `localStorage`; opening a card brings it back to the easel; removing, clearing, and restoring favorites are all one click.
6. **Lamplight** — the page starts in warm storybook daylight or deep teal-and-amber lamplight according to the visitor's local hour. The header toggle is a manual override for that page visit; the clock chip, or a reload, brings it back to the local clock.

![Fresh from the easel](images/fresh.webp)

## The two moods

The daylight and lamplight themes are not a color filter over one template. Each theme defines its own background gradients, ink and surface tokens, frame wood, and a full set of scene variables: wallpaper, window sky, landscape hills, curtains, fireplace plaster, firebox, rug, cat, and CSS-only wallpaper dots. The window swaps a sun for a moon and turns on a tiny field of stars; the room picks up the lamp glow and the fire grows warmer.

![Lamplight mode on a winter night](images/lamplight.webp)

## Following the visitor's local clock

No network or location permission is needed: `lib/clock.js` reads the browser's local `Date` once before first paint (via a tiny synchronous boot script in `<head>`, so there is no flash) and then refreshes every 30 seconds and whenever the tab becomes visible again.

| Local time | Period | Lighting | Window |
|---|---|---|---|
| 5:00–6:59 | dawn | daylight | pink sky, low sun, first stars |
| 7:00–11:59 | morning | daylight | clear blue sky, high sun |
| 12:00–16:59 | afternoon | daylight | warm blue-gold sky, high sun |
| 17:00–19:59 | dusk | lamplight | violet-coral sky, low sun, faint moon + stars |
| 20:00–4:59 | night | lamplight | indigo sky, moon + stars |

| Local month | Season | Outside the window | Page tint |
|---|---|---|---|
| Mar–May | spring | fresh greens, drifting petals | soft blossom/sage |
| Jun–Aug | summer | deep greens, slow golden motes | warm gold/teal |
| Sep–Nov | autumn | rust and amber trees, drifting leaves | honey/woodsmoke |
| Dec–Feb | winter | snowy hills, blue pines, falling flakes, frosted pane | cool cream/blue |

![The four seasons outside the cottage window](images/seasons.webp)

*Top row: spring morning and summer afternoon. Bottom row: autumn afternoon and winter night.*

The clock context sets `data-season` and `data-period` on `<html>` and the scene. CSS variables do the rest: `data-period` picks the window sky gradient, sun/moon opacity, low-sun position, stars, and sunbeam colour; `data-season` repaints the window hills and trees, turns on the matching particle layer (snow, petals, leaves, summer motes), adds a little frost in winter, and gently shifts the page background tint. The eyebrow under the header reads e.g. “Winter afternoon · 2:15 PM · kettle warm” and Pip's tap-to-greet lines include extra seasonal and time-of-day replies.

Seasons use Northern Hemisphere meteorological months. There is no hemisphere or geolocation lookup; extending `seasonForMonth` would be the place to add a user-selectable hemisphere.

Manual override: clicking the theme button flips the room for the rest of the visit and marks the clock chip. It is not stored anywhere—reloading the page, or clicking the clock chip, returns the cottage to the local clock. The clock chip stays reachable as a compact icon on phones.

## How a piece is composed

A piece is pure data:

```js
{
  id, prompt, seed, scene, paletteIndex, title,
  poem: { open: [4 lines], close: [4 lines], couplet: [2 lines], signature }
}
```

`composePiece(prompt, nonce, options)` in `lib/piece.js` is deterministic:

1. Normalize the prompt (trim, collapse whitespace, cap at 140 characters; empty falls back to a quiet rainy evening).
2. Hash `prompt + '|' + nonce` with FNV-1a to get a 32-bit seed, then seed a `mulberry32` PRNG.
3. Route keywords to one of six scenes. Order matters: rain and snow beat "evening", sea beats "morning", night beats "meadow" (so "fireflies over the meadow" is a night scene), and `rain(?!bow)` avoids turning "rainbow" into rain.
4. Pick a title, two whole stanzas, a couplet, a signature, and a palette index from that scene's pools.

Nothing time- or machine-dependent enters the composition, so the same saved piece re-renders identically forever. Art is never stored as an image; only the compact `seed`, `scene`, `paletteIndex`, and `prompt` are needed to repaint it at any size.

### The painter (`lib/art.js`)

`renderPainting(canvas, piece, { size })` draws in a 900×900 logical space scaled to the requested output size. Each scene has two hand-tuned palettes and shares a set of painters:

- **Sky & light** — three-stop vertical gradient, a glowing sun or cratered moon, layered clouds built as unioned ellipse paths (shadow, body, sunlit crown), and a star field for night scenes.
- **Land** — three wavy hill layers with vertical shading, a haze band at the horizon, a softly lit foreground, and a winding path with stepping stones from the cottage door.
- **Cottage** — thatched/striped roof with eave shadow and snow-cap variant, brick chimney with drifting smoke puffs, glowing panes with halos that strengthen at night and in gray weather, flower boxes, round attic window, and a little door step.
- **Trees** — shadow/main/highlight blob canopies that switch to warm leaf colors in autumn or blossom dots in spring, plus layered snow-dusted pines for night and winter.
- **Foreground** — seeded grass blades, curved-stem flower clusters (daisies, poppies, asters), butterflies, pumpkins, puddles with ripples, slanted rain, drifting snow, falling leaves, glowing fireflies, and birds.
- **Sea scenes** — a low sun with a broken glitter path across the water, layered wave strokes, a tiny sailboat, a distant lighthouse on a headland, a grassy cliff with Pip's cottage, and a dune with sea thrift in the foreground.
- **Prompt extras** — "rainbow" adds arcs behind the hills; "cat" sets a small orange cat by the cottage. Extras use the same PRNG stream, so they never disturb the rest of the painting.
- **Finish** — a low-alpha soft-light value-noise tile for paper grain, a vignette, and a small handwritten "Pip ♥" signature in the lower-right corner.

The palette contract is covered by tests: every scene has at least two palettes, each with a full set of valid hex colors and render metadata, so adding a palette can't silently leave a field undefined.

### The poems (`lib/poems.js`)

Each of the six scenes has its own rhyme book: four titles, three opening quatrains, three or four closing quatrains, and three or four closing couplets, all written by hand. A poem is assembled from **whole stanzas**, never individual lines. That is the central trick: every combination scans and rhymes cleanly, while repeated prompts still have plenty of variety through the choice of opening, closing, couplet, signature, title, and palette.

The result is rendered as two quatrains and an italic couplet on a ruled paper card, with lines fading up in sequence (disabled under `prefers-reduced-motion`). A copy button puts the title, stanzas, couplet, and signature on the clipboard.

## The cottage scene

The scene is a single `.scene` container with `container-type: inline-size` and an aspect-ratio box. Every interior detail—window, shelf, hearth, kettle, flames, rug, cat, easel, Pip, speech bubble, paint splats—is positioned in `cqw` or percentages, so the whole illustration scales as one composition from a 390 px phone to a wide desktop without a stack of breakpoints. Text inside the scene uses `clamp()` and one container query at 480 px so the speech bubble stays legible on phones.

Layering (back to front): wallpaper → sunbeam/lamp glow → floor/baseboard → window (landscape, clock sky, weather layer, frame) → shelf → fireplace → rug → cat → easel → Pip → paint splats → speech bubble.

Pip is a hand-authored inline SVG with grouped, animatable parts: a bob, head, sprout, blinking eyes, palette arm, and a brush arm with transforms anchored to the shoulder. CSS keyframes drive idle breathing, sprout sway, blinking, flame flicker, candle flames, kettle steam, cat breathing, and the making loop (faster brush strokes, happy work-bob, tilting head, pulsing canvas). The fire never stops moving, even when the page is idle.

![Phone layout](images/mobile.png)

On phones, the layout collapses to a single column: header simplification, wrapped prompt chips, a full-width scene, single-column result cards, and one-column scrapbook cards with always-visible remove buttons. Buttons are kept on one line and the page is checked for horizontal overflow in the interaction test.

## Persistence and privacy

| Key | Contents |
|---|---|
| `hearthlight.scrapbook.v1` | `{ version: 1, pieces: Piece[] }`; each piece is compact JSON (no data URLs) |

That is the only persisted state. Theme/lighting is derived from the local clock on every load; a manual override lives only in page memory.

On first visit, the scrapbook is seeded in memory with three deterministic favorites. Removing a favorite, clearing the shelf, or keeping a new piece writes the full list to `localStorage`; an explicit empty list stays empty across reloads until **Put Pip's favorites back** is pressed. All storage access is wrapped in `try/catch`, with a gentle toast if the browser refuses. The page makes no network requests beyond its own HTML, CSS, JS, and favicon.

## Accessibility notes

- Semantic landmarks and headings; a skip link to the composer.
- The scene is a keyboard-operable button (`Enter`/`Space`) with an accessible label; its speech bubble is a polite live region.
- Prompt chips, theme toggle, scrapbook cards, remove buttons, and result actions are real buttons with visible focus rings and labels.
- The making button exposes `disabled` and `aria-busy`; the keep button uses `aria-pressed` plus a changing label.
- `prefers-reduced-motion` removes scene and line animations and shortens the making sequence.
- The clock chip has a descriptive `aria-label` that includes the current season/period and whether the theme is manual; its icon is `aria-hidden` and it stays a 40 px target on phones.
- Small-text colors were darkened to keep helper copy readable in both themes; the poem paper uses its own fixed dark-on-cream palette so it stays readable in lamplight too.

## Tests

All tests are offline and need no downloaded browser.

```bash
npm test
```

31 Node tests cover the PRNG/hash, clock-to-period/season mapping and time formatting, scene routing (including the rainbow/rain edge case), prompt cleaning, deterministic composition, poem-pool integrity (line counts, lengths, duplicates, whole-stanza selection), palette contracts, and a mock-canvas pass that renders every scene × palette and verifies determinism, scene/palette differences, and prompt extras.

The browser check drives local Chrome over the DevTools Protocol with Node's built-in WebSocket:

```bash
node server.mjs &
google-chrome --headless=new --no-sandbox \
  --remote-debugging-port=9222 \
  --user-data-dir=/tmp/hearth-chrome about:blank &
APP_URL=http://localhost:5123/ node tests/interaction.check.mjs
```

Its 71 checks cover: first-visit favorites, painted canvases, clock-derived season/period/theme, clock chip + eyebrow text, manual-override + clock-chip reset, the making state, generated piece content, keep/unkeep, opening/removing/clearing/restoring scrapbook cards, the cottage greeting, clipboard copy, reload behavior (clock returns, scrapbook persists), mobile overflow/bubble bounds/icon clock chip, and zero uncaught runtime exceptions.

## Deliberate choices and limits

- **No server, no accounts, no model calls.** The charm is meant to come from a finite, trustworthy little machine that always answers instantly and never costs anything to run.
- **Curated language beats infinite slots.** A larger word-bank generator would produce more combinations but more nonsense; whole stanzas keep the poems worth reading.
- **Two palettes per scene** give visual variety without diluting the hand-tuned look. Extending variety is as simple as appending a palette object and adding it to the contract tests.
- **The clock sets atmosphere, not the artwork prompt.** The current painting stays a scrapbook piece; time and season repaint the cottage window, lighting, page tint, and Pip's greetings. Visitors can still ask for any scene at any hour.
- **Pip's scrapbook lives in one browser.** There is no sync or export of the list itself, only per-painting PNG download and poem copy.
- **The soup of sound is visual.** The scene has motion but no audio; nothing autoplays, and the page stays quiet.
- **Seasons are month-based and Northern Hemisphere.** There is no geolocation or timezone hemisphere guess; the clock is only used for local hour and month.

## File map

| Path | Purpose |
|---|---|
| `server.mjs` | Dependency-free static server, traversal-guarded |
| `index.html` | Page structure and inline SVG cottage/Pip/cat/shelf |
| `styles.css` | Theme tokens, scene, layout, responsive and motion rules |
| `app.js` | DOM wiring, composer, scrapbook, clipboard, download, theme |
| `lib/clock.js` | Local hour → period/theme, month → season, clock labels, seasonal greetings |
| `lib/core.js` | Hash, PRNG, prompt-to-scene routing |
| `lib/piece.js` | Prompt cleaning and deterministic piece composition |
| `lib/poems.js` | Handwritten stanza pools and poem assembly |
| `lib/art.js` | Palettes and the Canvas 2D painter |
| `tests/*.test.mjs` | Unit tests |
| `tests/interaction.check.mjs` | Local-Chrome CDP interaction check |
| `docs/images/` | Screenshots used in docs |
