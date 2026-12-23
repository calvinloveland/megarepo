/**
 * Interaction check for Hearthlight, driven over the Chrome DevTools Protocol
 * with Node's built-in WebSocket. No Playwright install, no browser download,
 * and no internet access: it only talks to your local server and local Chrome.
 *
 * Usage:
 *   node server.mjs &
 *   google-chrome --headless=new --no-sandbox --remote-debugging-port=9222 \
 *     --user-data-dir=/tmp/hearth-chrome about:blank &
 *   APP_URL=http://localhost:5123/ node tests/interaction.check.mjs
 */
const CDP = process.env.CDP_URL ?? 'http://127.0.0.1:9222';
const APP_URL = process.env.APP_URL ?? 'http://localhost:5123/';
const ORIGIN = new URL(APP_URL).origin;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

let target;
try {
  target = await (await fetch(`${CDP}/json/new?${encodeURIComponent(APP_URL)}`, { method: 'PUT' })).json();
} catch {
  console.error(`Cannot reach a local Chrome at ${CDP}.`);
  console.error('Start one first (see the usage block above); this check only uses localhost.');
  process.exit(2);
}

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.onopen = resolve;
  ws.onerror = reject;
});

let nextId = 0;
const pending = new Map();
let exceptions = [];
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id) {
    const resolve = pending.get(message.id);
    if (resolve) {
      pending.delete(message.id);
      resolve(message);
    }
    return;
  }
  if (message.method === 'Runtime.exceptionThrown') {
    exceptions.push(message.params.exceptionDetails);
  }
};
function send(method, params = {}) {
  const id = ++nextId;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((resolve) => pending.set(id, resolve));
}
async function evaluate(expression, options = {}) {
  const response = await send('Runtime.evaluate', {
    expression,
    returnByValue: true,
    awaitPromise: true,
    ...options,
  });
  if (response.result?.exceptionDetails) {
    throw new Error(JSON.stringify(response.result.exceptionDetails));
  }
  return response.result.result.value;
}
async function waitFor(expression, timeout = 6000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try {
      if (await evaluate(expression)) return true;
    } catch {
      /* navigation in progress */
    }
    await sleep(80);
  }
  return false;
}
async function navigate(url) {
  await send('Page.navigate', { url });
  return waitFor(`document.documentElement.dataset.ready === 'true'`, 8000);
}
async function click(selector) {
  return evaluate(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) throw new Error('missing ${selector}'); el.click(); return true; })()`);
}

await send('Runtime.enable');
await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
try {
  await send('Browser.grantPermissions', {
    origin: ORIGIN,
    permissions: ['clipboardReadWrite', 'clipboardSanitizedWrite'],
  });
} catch {
  /* Clipboard permission is optional; the copy check can still pass via fallback. */
}

await sleep(500);
// Always start from a clean, predictable first visit even if the browser profile
// already has a scrapbook from an earlier run.
await evaluate(`localStorage.removeItem('hearthlight.scrapbook.v1'); localStorage.removeItem('hearthlight.theme.v1'); true`);
await navigate(APP_URL);
exceptions = [];

const results = [];
function check(name, pass, detail = '') {
  results.push({ name, pass: Boolean(pass), detail });
}
const countCards = () => evaluate(`document.querySelectorAll('.scrap-card').length`);
const poemLines = () => evaluate(`document.querySelectorAll('#poemBody .poem-line').length`);
const text = (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? ''`);

// Initial studio state -------------------------------------------------------
check('ready flag is set', await waitFor(`document.documentElement.dataset.ready === 'true'`, 2000));
check('three shelf favorites on first visit', (await countCards()) === 3, String(await countCards()));
check('nav badge counts the favorites', (await text('#navCount')).trim() === '3', await text('#navCount'));
check('initial art is painted on the main canvas', (await evaluate(`document.getElementById('artCanvas').toDataURL('image/png').length`)) > 12000);
check('initial art is painted on the easel', (await evaluate(`document.getElementById('easelCanvas').toDataURL('image/png').length`)) > 8000);
check('initial piece is the rain painting', (await text('#artTitle')) === 'A Small Blue Weather', await text('#artTitle'));
check('poem has two quatrains and a couplet', (await poemLines()) === 10, String(await poemLines()));
check('poem has a title and signature', (await text('#poemTitle')).length > 3 && (await text('#poemSignature')).includes('Pip'));
check('fresh note quotes the prompt', (await text('#freshNote')).includes('rain on the roof'));
check('initial piece is marked as kept', (await evaluate(`document.getElementById('keepButton').getAttribute('aria-pressed')`)) === 'true');
check('six prompt chips are offered', (await evaluate(`document.querySelectorAll('.idea-chip').length`)) === 6);

// Clock-driven time of day and season ---------------------------------------
const initialClock = await evaluate(`(() => {
  const expected = window.__hearthlight.getClockContext();
  return {
    expected,
    docTheme: document.documentElement.dataset.theme,
    docSeason: document.documentElement.dataset.season,
    docPeriod: document.documentElement.dataset.period,
    sceneSeason: document.getElementById('scene').dataset.season,
    scenePeriod: document.getElementById('scene').dataset.period,
    eyebrow: document.getElementById('clockEyebrow').textContent,
    chip: document.getElementById('clockChip').textContent.replace(/\\s+/g, ' ').trim(),
    auto: window.__hearthlight.state.autoTheme,
  };
})()`);
check(
  'season matches the local clock',
  initialClock.docSeason === initialClock.expected.season && initialClock.sceneSeason === initialClock.expected.season,
  `${initialClock.docSeason} / ${initialClock.sceneSeason} vs ${initialClock.expected.season}`,
);
check(
  'period matches the local clock',
  initialClock.docPeriod === initialClock.expected.period && initialClock.scenePeriod === initialClock.expected.period,
  `${initialClock.docPeriod} / ${initialClock.scenePeriod} vs ${initialClock.expected.period}`,
);
check(
  'theme starts from the local clock',
  initialClock.docTheme === initialClock.expected.theme,
  `${initialClock.docTheme} vs ${initialClock.expected.theme}`,
);
check(
  'eyebrow shows season, period and time',
  initialClock.eyebrow === initialClock.expected.eyebrow,
  initialClock.eyebrow,
);
check(
  'clock chip shows season and time',
  initialClock.chip.includes(initialClock.expected.seasonLabel) && initialClock.chip.includes(initialClock.expected.timeLabel),
  initialClock.chip,
);
check('auto clock mode is on at load', initialClock.auto === true);

// Asking Pip to make a new piece --------------------------------------------
await evaluate(`document.querySelector('.idea-chip[data-prompt="tomato garden in July"]').click()`);
check('making state disables the button', await evaluate(`document.getElementById('makeButton').disabled === true`));
check('making state animates the scene', (await evaluate(`document.getElementById('scene').dataset.making`)) === 'true');
check('speech bubble comments while working', (await text('#speechText')).includes('Mixing sky'), await text('#speechText'));
const made = await waitFor(
  `window.__hearthlight.state.current.scene === 'garden' && window.__hearthlight.state.isMaking === false`,
  6000,
);
check('a garden piece is generated', made);
check('new title is shown', (await text('#artTitle')) !== 'A Small Blue Weather', await text('#artTitle'));
check('prompt is echoed in the fresh note', (await text('#freshNote')).includes('tomato garden in July'), await text('#freshNote'));
check('new poem still has ten lines', (await poemLines()) === 10, String(await poemLines()));
check('new piece is not auto-saved', (await evaluate(`document.getElementById('keepButton').getAttribute('aria-pressed')`)) === 'false');
check('new piece leaves the shelf count alone', (await countCards()) === 3, String(await countCards()));
check('scene settles after making', (await evaluate(`document.getElementById('scene').dataset.making`)) === 'false');
check('button is enabled again', await evaluate(`document.getElementById('makeButton').disabled === false`));
check('new art canvas changed', (await evaluate(`document.getElementById('artCanvas').toDataURL('image/png').length`)) > 12000);

// Keep toggling --------------------------------------------------------------
await click('#keepButton');
await sleep(150);
check('keeping adds a fourth card', (await countCards()) === 4, String(await countCards()));
check('keep button becomes pressed', (await evaluate(`document.getElementById('keepButton').getAttribute('aria-pressed')`)) === 'true');
check('keep button label updates', (await text('#keepButtonLabel')) === 'In the scrapbook', await text('#keepButtonLabel'));
check('scrapbook is written to localStorage', (await evaluate(`JSON.parse(localStorage.getItem('hearthlight.scrapbook.v1')).pieces.length`)) === 4);
check('badge updates after keeping', (await text('#navCount')).trim() === '4');
await click('#keepButton');
await sleep(150);
check('unkeeping removes the card', (await countCards()) === 3, String(await countCards()));
check('unkeeping clears the pressed state', (await evaluate(`document.getElementById('keepButton').getAttribute('aria-pressed')`)) === 'false');
await click('#keepButton');
await sleep(150);
check('re-keeping restores the card', (await countCards()) === 4, String(await countCards()));

// Theme toggle / manual override --------------------------------------------
const autoTheme = initialClock.expected.theme;
const manualTheme = autoTheme === 'day' ? 'night' : 'day';
await click('#themeToggle');
await sleep(150);
check('theme toggle switches away from the clock theme', (await evaluate(`document.documentElement.dataset.theme`)) === manualTheme);
check(
  'theme button label reflects the action',
  (await text('#themeLabel')) === (manualTheme === 'day' ? 'Lamplight' : 'Daylight'),
  await text('#themeLabel'),
);
check('manual override is marked on the clock chip', await evaluate(`document.getElementById('clockChip').classList.contains('is-manual')`));
check('manual override is not saved over the clock', (await evaluate(`localStorage.getItem('hearthlight.theme.v1')`)) === null);
await click('#clockChip');
await sleep(150);
check('clock chip restores the clock theme', (await evaluate(`document.documentElement.dataset.theme`)) === autoTheme);
check('manual marker clears after returning to the clock', (await evaluate(`document.getElementById('clockChip').classList.contains('is-manual')`)) === false);
check('auto mode is active again', (await evaluate(`window.__hearthlight.state.autoTheme`)) === true);

// Scrapbook open, remove, clear, restore ------------------------------------
await evaluate(`[...document.querySelectorAll('.scrap-open')].find((b) => b.dataset.id === 'shelf-night').click()`);
await sleep(250);
check('opening a scrapbook card shows its art', (await text('#artTitle')) === 'Firefly Night', await text('#artTitle'));
check('opening a card updates the status line', (await text('#sceneStatus')).includes('Firefly Night'), await text('#sceneStatus'));
check('opening a kept card shows it as kept', (await evaluate(`document.getElementById('keepButton').getAttribute('aria-pressed')`)) === 'true');

const savedId = await evaluate(`window.__hearthlight.state.current.id`);
await evaluate(`document.querySelector('.scrap-card[data-id="${savedId}"] .scrap-remove').click()`);
await sleep(150);
check('removing a card works while it is open', (await countCards()) === 3, String(await countCards()));
check('removing the open card updates the keep button', (await evaluate(`document.getElementById('keepButton').getAttribute('aria-pressed')`)) === 'false');

await click('#clearScrapbook');
await sleep(150);
check('clearing empties the shelf', (await countCards()) === 0, String(await countCards()));
check('empty state appears', await evaluate(`!document.getElementById('emptyState').hidden`));
check('badge shows zero when empty', (await text('#navCount')).trim() === '0');
check('empty shelf is persisted', (await evaluate(`JSON.parse(localStorage.getItem('hearthlight.scrapbook.v1')).pieces.length`)) === 0);
await click('#restoreFavorites');
await sleep(150);
check('favorites can be restored', (await countCards()) === 3, String(await countCards()));
check('empty state hides again', await evaluate(`document.getElementById('emptyState').hidden`));
check('restored favorites are persisted', (await evaluate(`JSON.parse(localStorage.getItem('hearthlight.scrapbook.v1')).pieces.length`)) === 3);

// Greeting -------------------------------------------------------------------
const speechBefore = await text('#speechText');
await click('#scene');
await sleep(100);
check('tapping the cottage makes Pip say something new', (await text('#speechText')) !== speechBefore, await text('#speechText'));

// Copy poem ------------------------------------------------------------------
const copyResult = await evaluate(`(async () => {
  const title = window.__hearthlight.state.current.title;
  document.getElementById('copyPoemButton').click();
  await new Promise((r) => setTimeout(r, 250));
  const label = document.getElementById('copyPoemLabel').textContent;
  let clip = '';
  try { clip = await navigator.clipboard.readText(); } catch { clip = ''; }
  return { label, clip, title };
})()`, { userGesture: true });
check(
  'copy poem puts the poem on the clipboard',
  copyResult.label === 'Copied!' &&
    copyResult.clip.startsWith(copyResult.title) &&
    copyResult.clip.includes('— Pip') &&
    copyResult.clip.split('\n').length >= 14,
  JSON.stringify(copyResult).slice(0, 200),
);

// Reload persistence ---------------------------------------------------------
await click('#themeToggle');
await sleep(150);
check('manual override is active before reload', (await evaluate(`document.documentElement.dataset.theme`)) === manualTheme);
const reloaded = await navigate(APP_URL);
check('page reloads cleanly', reloaded);
const reloadClock = await evaluate(`(() => {
  const expected = window.__hearthlight.getClockContext();
  return {
    expected,
    docTheme: document.documentElement.dataset.theme,
    docSeason: document.documentElement.dataset.season,
    docPeriod: document.documentElement.dataset.period,
    auto: window.__hearthlight.state.autoTheme,
  };
})()`);
check(
  'reload returns to the local clock theme',
  reloadClock.docTheme === reloadClock.expected.theme && reloadClock.auto === true,
  `${reloadClock.docTheme} vs ${reloadClock.expected.theme} (auto ${reloadClock.auto})`,
);
check(
  'reload keeps the clock season and period',
  reloadClock.docSeason === reloadClock.expected.season && reloadClock.docPeriod === reloadClock.expected.period,
  `${reloadClock.docSeason}/${reloadClock.docPeriod}`,
);
check('scrapbook persists across reload', (await countCards()) === 3, String(await countCards()));
check('reloaded shelf still opens the first favorite', (await text('#artTitle')).length > 2, await text('#artTitle'));

// Mobile layout --------------------------------------------------------------
await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await sleep(400);
const mobile = await evaluate(`(() => {
  const scene = document.getElementById('scene').getBoundingClientRect();
  const art = document.getElementById('artCanvas').getBoundingClientRect();
  const keep = document.getElementById('keepButton').getBoundingClientRect();
  const message = document.querySelector('.speech p').getBoundingClientRect();
  const clock = document.getElementById('clockChip');
  const clockRect = clock.getBoundingClientRect();
  return {
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    sceneWidth: scene.width,
    sceneRight: scene.right,
    artWidth: art.width,
    keepHeight: keep.height,
    messageWidth: message.width,
    messageHeight: message.height,
    clockWidth: clockRect.width,
    clockTextDisplay: getComputedStyle(clock.querySelector('.clock-text')).display,
  };
})()`);
check('no horizontal overflow on a phone', mobile.overflow <= 1, `overflow ${mobile.overflow}px`);
check('scene is still generous on a phone', mobile.sceneWidth > 300, `${mobile.sceneWidth}px`);
check('art canvas scales to the phone width', mobile.artWidth > 280, `${mobile.artWidth}px`);
check('speech bubble stays inside the scene', mobile.messageWidth > 60 && mobile.messageHeight > 20, JSON.stringify(mobile));
check('keep button stays a single-line pill on a phone', mobile.keepHeight <= 48, `${mobile.keepHeight}px`);
check(
  'clock chip stays reachable as an icon on a phone',
  mobile.clockWidth >= 36 && mobile.clockWidth <= 46 && mobile.clockTextDisplay === 'none',
  JSON.stringify(mobile),
);
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });

// Errors ---------------------------------------------------------------------
check('no uncaught runtime exceptions', exceptions.length === 0, exceptions.map((e) => e.text).join('; '));

let failed = 0;
for (const result of results) {
  if (!result.pass) failed += 1;
  console.log(`${result.pass ? 'ok  ' : 'FAIL'} ${result.name}${result.pass || !result.detail ? '' : ` — ${result.detail}`}`);
}
console.log(`\n${results.length - failed}/${results.length} checks passed`);
ws.close();
process.exit(failed ? 1 : 0);
