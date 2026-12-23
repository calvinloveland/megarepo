# Hearthlight

A tiny cottage studio where a little agent named **Pip** paints generative pictures and writes little poems for you.

Ask for a mood, a weather, or a small feeling—rain on the roof, fireflies over the meadow, first snow at the cottage—and Pip makes a painting for the easel and a poem for the tea tin. Keep favorites in a browser-local scrapbook, download paintings as PNGs, and watch the cottage follow your local clock: daylight or lamplight, seasonal window weather, and a seasonal page tint all change with the time and month.

- **No accounts, no backend, no network calls**: plain HTML, CSS, native ES modules, and Canvas 2D.
- **Clock-aware studio**: dawn/morning/afternoon use daylight, dusk/night use lamplight; the window and page tint follow spring, summer, autumn, or winter; a header clock chip shows the local season and time.
- **Six procedural painting scenes** (rain, night, garden, snow, autumn, sea), each with two palettes, plus prompt-aware extras like a rainbow or a cat.
- **Rhymed poems** assembled from complete stanzas, so every result reads cleanly.
- **Living cottage scene** with an SVG Pip, flickering hearth, steaming kettle, a canvas that updates with each piece, and a window that changes with the actual season and hour.
- **Scrapbook** persisted in `localStorage`; three shelf favorites included on first visit.

![Hearthlight — daylight studio](docs/images/desktop.webp)

Run it with no build step:

```bash
node server.mjs          # http://localhost:5123
npm test                 # deterministic unit tests (Node test runner)
```

The browser interaction check uses only local Chrome + the DevTools Protocol; see [`docs/index.md`](docs/index.md#tests). Registered in the megarepo launcher as `hearthlight` on port 5123.

Canonical docs: [`docs/index.md`](docs/index.md).
