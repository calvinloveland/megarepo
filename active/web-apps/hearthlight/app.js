import { SCENE_NAMES } from './lib/core.js';
import { DEFAULT_PROMPT, PROMPT_IDEAS, composePiece, cleanPrompt } from './lib/piece.js';
import { renderPainting } from './lib/art.js';
import { getClockContext, seasonalGreetings } from './lib/clock.js';

const STORAGE_KEY = 'hearthlight.scrapbook.v1';

const FAVORITE_SEEDS = [
  { id: 'shelf-rain', prompt: 'rain on the roof', nonce: 'shelf-rain-v3' },
  { id: 'shelf-night', prompt: 'fireflies over the meadow', nonce: 'shelf-night-v4' },
  { id: 'shelf-snow', prompt: 'first snow at the cottage', nonce: 'shelf-snow-v2' },
];

const GREETINGS = [
  'Oh, hello! Mind the wet paint.',
  'The kettle’s on. Stay as long as you like.',
  'I’m glad you came by. The light’s lovely today.',
  'That chair? It’s yours. I saved it.',
  'I made you a little something. It’s almost dry.',
  'The cat’s asleep, so we can talk about anything.',
  'Welcome in! Wipe your boots on the poem.',
];

const $ = (selector) => document.querySelector(selector);

const els = {
  prompt: $('#prompt'),
  composer: $('#composer'),
  makeButton: $('#makeButton'),
  makeLabel: $('#makeButton .make-button-label'),
  promptIdeas: $('#promptIdeas'),
  scene: $('#scene'),
  speechText: $('#speechText'),
  sceneStatus: $('#sceneStatus'),
  easelCanvas: $('#easelCanvas'),
  artCanvas: $('#artCanvas'),
  artTitle: $('#artTitle'),
  artSub: $('#artSub'),
  freshNote: $('#freshNote'),
  fresh: $('#fresh'),
  keepButton: $('#keepButton'),
  keepButtonLabel: $('#keepButtonLabel'),
  downloadButton: $('#downloadButton'),
  poemTitle: $('#poemTitle'),
  poemBody: $('#poemBody'),
  poemSignature: $('#poemSignature'),
  copyPoemButton: $('#copyPoemButton'),
  copyPoemLabel: $('#copyPoemLabel'),
  scrapbookGrid: $('#scrapbookGrid'),
  emptyState: $('#emptyState'),
  clearScrapbook: $('#clearScrapbook'),
  restoreFavorites: $('#restoreFavorites'),
  navCount: $('#navCount'),
  themeToggle: $('#themeToggle'),
  themeLabel: $('#themeLabel'),
  clockChip: $('#clockChip'),
  clockIcon: $('#clockIcon'),
  clockText: $('#clockText'),
  clockEyebrow: $('#clockEyebrow'),
  themeMeta: document.querySelector('meta[name="theme-color"]'),
  toast: $('#toast'),
};

const state = {
  theme: 'day',
  autoTheme: true,
  clock: null,
  current: null,
  scrapbook: [],
  isMaking: false,
};

let toastTimer = null;
let copyResetTimer = null;
let lastGreeting = -1;

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function showToast(message) {
  if (!els.toast) return;
  els.toast.textContent = message;
  els.toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.remove('show'), 2600);
}

function makeFavorites() {
  return FAVORITE_SEEDS.map(({ id, prompt, nonce }) => composePiece(prompt, nonce, { id }));
}

function isValidPiece(piece) {
  return Boolean(
    piece &&
      typeof piece.id === 'string' &&
      typeof piece.title === 'string' &&
      typeof piece.prompt === 'string' &&
      typeof piece.seed === 'number' &&
      typeof piece.paletteIndex === 'number' &&
      SCENE_NAMES[piece.scene] &&
      piece.poem &&
      Array.isArray(piece.poem.open) &&
      Array.isArray(piece.poem.close) &&
      Array.isArray(piece.poem.couplet) &&
      typeof piece.poem.signature === 'string',
  );
}

function loadScrapbook() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !Array.isArray(parsed.pieces)) return null;
    return parsed.pieces.filter(isValidPiece);
  } catch {
    return null;
  }
}

function persistScrapbook() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 1, pieces: state.scrapbook }));
    return true;
  } catch {
    showToast('The browser wouldn’t let me reach the shelf.');
    return false;
  }
}

function formatDate(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  try {
    return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(date);
  } catch {
    return '';
  }
}

function setSpeech(text) {
  if (els.speechText) els.speechText.textContent = text;
}

function setStatus(text) {
  if (els.sceneStatus) els.sceneStatus.textContent = text;
}

function setTheme(theme) {
  const next = theme === 'night' ? 'night' : 'day';
  state.theme = next;
  document.documentElement.dataset.theme = next;
  const isDay = next === 'day';
  if (els.themeLabel) els.themeLabel.textContent = isDay ? 'Lamplight' : 'Daylight';
  if (els.themeToggle) {
    const label = isDay ? 'Switch to lamplight mode' : 'Switch to daylight mode';
    els.themeToggle.setAttribute('aria-label', label);
    els.themeToggle.title = label;
  }
  if (els.themeMeta) {
    els.themeMeta.setAttribute('content', isDay ? (state.clock?.season === 'winter' ? '#F1EBE4' : '#F4EADB') : '#101C1D');
  }
}

function updateClockChip() {
  if (!els.clockChip || !state.clock) return;
  const context = state.clock;
  const manual = !state.autoTheme;
  els.clockChip.classList.toggle('is-manual', manual);
  const label = manual
    ? `Manual theme for this visit. Click to follow your local clock again (${context.seasonLabel} ${context.periodLabel}, ${context.timeLabel}).`
    : `Pip is following your local clock: ${context.seasonLabel} ${context.periodLabel}, ${context.timeLabel}.`;
  els.clockChip.setAttribute('aria-label', label);
  els.clockChip.title = label;
}

function applyClockContext(context, forceTheme = false) {
  state.clock = context;
  const root = document.documentElement;
  root.dataset.season = context.season;
  root.dataset.period = context.period;
  els.scene.dataset.season = context.season;
  els.scene.dataset.period = context.period;
  if (els.clockIcon) els.clockIcon.textContent = context.seasonIcon;
  if (els.clockText) els.clockText.textContent = `${context.seasonLabel} · ${context.timeLabel}`;
  if (els.clockEyebrow) els.clockEyebrow.textContent = context.eyebrow;
  if (forceTheme || state.autoTheme) setTheme(context.theme);
  updateClockChip();
}

function refreshClock() {
  const next = getClockContext();
  const previous = state.clock;
  if (
    !previous ||
    next.season !== previous.season ||
    next.period !== previous.period ||
    next.timeLabel !== previous.timeLabel
  ) {
    applyClockContext(next);
  }
}

function updateKeepButtonState() {
  if (!state.current) return;
  const kept = state.scrapbook.some((piece) => piece.id === state.current.id);
  els.keepButton.setAttribute('aria-pressed', String(kept));
  els.keepButtonLabel.textContent = kept ? 'In the scrapbook' : 'Keep in scrapbook';
  els.keepButton.title = kept ? 'Click to take this piece out of the scrapbook' : 'Save this piece in the scrapbook';
}

function renderPromptIdeas() {
  els.promptIdeas.replaceChildren();
  for (const idea of PROMPT_IDEAS) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'idea-chip';
    button.dataset.prompt = idea;
    button.textContent = idea;
    button.title = `Ask Pip for “${idea}”`;
    els.promptIdeas.appendChild(button);
  }
}

function renderPoem(poem) {
  els.poemBody.replaceChildren();
  let lineIndex = 0;
  const stanzaGroups = [
    ['', poem.open],
    ['', poem.close],
    ['couplet', poem.couplet],
  ];
  for (const [extraClass, lines] of stanzaGroups) {
    const paragraph = document.createElement('p');
    paragraph.className = `stanza${extraClass ? ` ${extraClass}` : ''}`;
    for (const line of lines) {
      const span = document.createElement('span');
      span.className = 'poem-line';
      span.style.setProperty('--line', String(lineIndex));
      span.textContent = line;
      paragraph.appendChild(span);
      lineIndex += 1;
    }
    els.poemBody.appendChild(paragraph);
  }
  els.poemSignature.textContent = poem.signature;
}

function applyPiece(piece, options = {}) {
  state.current = piece;

  renderPainting(els.artCanvas, piece, { size: 900 });
  els.artCanvas.setAttribute(
    'aria-label',
    `${piece.title}: a ${SCENE_NAMES[piece.scene].toLowerCase()} painting made by Pip for the prompt “${piece.prompt}”`,
  );

  renderPainting(els.easelCanvas, piece, { size: 720 });
  els.poemTitle.textContent = piece.title;
  els.artTitle.textContent = piece.title;
  const number = String(piece.seed % 1000).padStart(3, '0');
  els.artSub.textContent = `Painted by Pip · watercolor & pixels · No. ${number}`;
  els.freshNote.textContent = `Prompted with “${piece.prompt}”.`;
  els.freshNote.title = piece.prompt;
  renderPoem(piece.poem);
  if (options.updatePrompt !== false) els.prompt.value = piece.prompt;
  updateKeepButtonState();

  if (options.animate) {
    els.scene.classList.remove('is-revealing');
    void els.scene.offsetWidth;
    els.scene.classList.add('is-revealing');
    setTimeout(() => els.scene.classList.remove('is-revealing'), 800);
  }
}

function formatScrapSub(piece) {
  const scene = SCENE_NAMES[piece.scene] ?? 'Painting';
  if (piece.savedAt) {
    const when = formatDate(piece.savedAt);
    return when ? `${scene} · kept ${when}` : `${scene} · kept in your scrapbook`;
  }
  return `${scene} · from Pip’s shelf`;
}

function buildScrapCard(piece) {
  const card = document.createElement('article');
  card.className = 'scrap-card';
  card.dataset.id = piece.id;

  const open = document.createElement('button');
  open.type = 'button';
  open.className = 'scrap-open';
  open.dataset.action = 'open';
  open.dataset.id = piece.id;
  open.setAttribute('aria-label', `Open “${piece.title}” in the studio`);

  const art = document.createElement('span');
  art.className = 'scrap-art';
  const canvas = document.createElement('canvas');
  canvas.width = 460;
  canvas.height = 460;
  canvas.setAttribute('aria-hidden', 'true');
  renderPainting(canvas, piece, { size: 460 });
  art.appendChild(canvas);

  const info = document.createElement('span');
  info.className = 'scrap-info';
  const title = document.createElement('span');
  title.className = 'scrap-title';
  title.textContent = piece.title;
  const sub = document.createElement('span');
  sub.className = 'scrap-sub';
  sub.textContent = formatScrapSub(piece);
  const prompt = document.createElement('span');
  prompt.className = 'scrap-prompt';
  prompt.textContent = `“${piece.prompt}”`;
  info.append(title, sub, prompt);
  open.append(art, info);

  const remove = document.createElement('button');
  remove.type = 'button';
  remove.className = 'scrap-remove';
  remove.dataset.action = 'remove';
  remove.dataset.id = piece.id;
  remove.setAttribute('aria-label', `Remove “${piece.title}” from the scrapbook`);
  remove.title = 'Remove from the scrapbook';
  remove.textContent = '×';

  card.append(open, remove);
  return card;
}

function renderScrapbook() {
  els.scrapbookGrid.replaceChildren();
  for (const piece of state.scrapbook) {
    els.scrapbookGrid.appendChild(buildScrapCard(piece));
  }
  els.navCount.textContent = String(state.scrapbook.length);
  els.emptyState.hidden = state.scrapbook.length > 0;
  els.scrapbookGrid.hidden = state.scrapbook.length === 0;
  els.clearScrapbook.disabled = state.scrapbook.length === 0;
  els.clearScrapbook.hidden = state.scrapbook.length === 0;
  updateKeepButtonState();
}

function removePiece(id) {
  const index = state.scrapbook.findIndex((piece) => piece.id === id);
  if (index < 0) return;
  const [removed] = state.scrapbook.splice(index, 1);
  persistScrapbook();
  renderScrapbook();
  showToast(`Took “${removed.title}” off the shelf.`);
}

function openPiece(id) {
  const piece = state.scrapbook.find((item) => item.id === id);
  if (!piece) return;
  applyPiece(piece);
  setStatus(`Showing “${piece.title}”`);
  setSpeech('That one’s a favorite of mine. Want to make a friend for it?');
  els.fresh.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' });
}

function toggleKeepCurrent() {
  if (!state.current) return;
  const index = state.scrapbook.findIndex((piece) => piece.id === state.current.id);
  if (index >= 0) {
    const [removed] = state.scrapbook.splice(index, 1);
    persistScrapbook();
    renderScrapbook();
    showToast(`Took “${removed.title}” off the shelf.`);
    return;
  }
  const saved = { ...state.current, savedAt: new Date().toISOString() };
  state.scrapbook.unshift(saved);
  state.current = saved;
  persistScrapbook();
  renderScrapbook();
  showToast(`Tucked “${saved.title}” into the scrapbook.`);
}

function clearScrapbook() {
  if (!state.scrapbook.length) return;
  state.scrapbook = [];
  persistScrapbook();
  renderScrapbook();
  showToast('Scrapbook cleared — the shelf is all yours.');
}

function restoreFavorites() {
  state.scrapbook = makeFavorites();
  persistScrapbook();
  renderScrapbook();
  showToast('Pip’s three favorites are back on the shelf.');
}

async function makePiece(promptInput) {
  if (state.isMaking) return;
  const prompt = cleanPrompt(promptInput);
  els.prompt.value = prompt;
  state.isMaking = true;
  els.makeButton.disabled = true;
  els.makeButton.setAttribute('aria-busy', 'true');
  els.makeLabel.textContent = 'Pip is making something…';
  els.scene.dataset.making = 'true';
  els.scene.classList.remove('is-greeting');
  setStatus('Pip is in the studio');

  const phases = [
    ['Mixing sky and kettle-steam…', 'Pip is mixing colors'],
    ['Sketching the little house in…', 'Pip is sketching the cottage'],
    ['Hunting for a rhyme that fits…', 'Pip is hunting for a rhyme'],
  ];
  const delay = reducedMotion() ? 35 : 440;
  for (const [speech, status] of phases) {
    setSpeech(speech);
    setStatus(status);
    await wait(delay);
  }

  const nonce = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const id = `piece-${Date.now().toString(36)}-${Math.floor(Math.random() * 46656).toString(36)}`;
  const piece = composePiece(prompt, nonce, { id, createdAt: new Date().toISOString() });
  applyPiece(piece, { animate: true });

  state.isMaking = false;
  els.makeButton.disabled = false;
  els.makeButton.removeAttribute('aria-busy');
  els.makeLabel.textContent = 'Ask Pip to make something';
  els.scene.dataset.making = 'false';
  setStatus('Fresh off the easel');
  setSpeech('Oh, I like this one. Shall we keep it?');
  requestAnimationFrame(() => {
    els.fresh.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' });
  });
}

async function copyText(text) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      /* Fall through to the older path. */
    }
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  let copied = false;
  try {
    copied = document.execCommand('copy');
  } catch {
    copied = false;
  }
  area.remove();
  return copied;
}

function poemToText(piece) {
  return [
    piece.title,
    '',
    ...piece.poem.open,
    '',
    ...piece.poem.close,
    '',
    ...piece.poem.couplet,
    '',
    piece.poem.signature,
  ].join('\n');
}

async function copyPoem() {
  if (!state.current) return;
  const copied = await copyText(poemToText(state.current));
  if (!copied) {
    showToast('I couldn’t reach the clipboard — try selecting the poem instead.');
    return;
  }
  els.copyPoemLabel.textContent = 'Copied!';
  clearTimeout(copyResetTimer);
  copyResetTimer = setTimeout(() => {
    els.copyPoemLabel.textContent = 'Copy poem';
  }, 1700);
  showToast('Poem copied to your clipboard.');
}

function slugify(text) {
  return String(text)
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48) || 'painting';
}

function downloadPainting() {
  if (!state.current) return;
  const filename = `hearthlight-${slugify(state.current.title)}.png`;
  const link = document.createElement('a');
  link.href = els.artCanvas.toDataURL('image/png');
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  showToast(`Saved ${filename} to your downloads.`);
}

function greet() {
  if (state.isMaking) {
    setSpeech('One more brushstroke and it’s yours!');
  } else {
    const lines = [...GREETINGS, ...seasonalGreetings(state.clock)];
    let index = Math.floor(Math.random() * lines.length);
    if (index === lastGreeting && lines.length > 1) index = (index + 1) % lines.length;
    lastGreeting = index;
    setSpeech(lines[index]);
  }
  els.scene.classList.remove('is-greeting');
  void els.scene.offsetWidth;
  els.scene.classList.add('is-greeting');
  setTimeout(() => els.scene.classList.remove('is-greeting'), 480);
}

function bindEvents() {
  els.composer.addEventListener('submit', (event) => {
    event.preventDefault();
    makePiece(els.prompt.value);
  });

  els.promptIdeas.addEventListener('click', (event) => {
    const chip = event.target.closest('.idea-chip');
    if (!chip) return;
    els.prompt.value = chip.dataset.prompt;
    makePiece(chip.dataset.prompt);
  });

  els.themeToggle.addEventListener('click', () => {
    state.autoTheme = false;
    setTheme(state.theme === 'day' ? 'night' : 'day');
    updateClockChip();
    showToast('Manual theme for this visit. Tap the clock chip to follow your clock again.');
  });

  els.clockChip.addEventListener('click', () => {
    const wasManual = !state.autoTheme;
    state.autoTheme = true;
    const context = getClockContext();
    applyClockContext(context, true);
    showToast(
      wasManual
        ? 'Back on your local clock.'
        : `Pip is following your local clock: ${context.seasonLabel} ${context.periodLabel}.`,
    );
  });

  els.keepButton.addEventListener('click', toggleKeepCurrent);
  els.downloadButton.addEventListener('click', downloadPainting);
  els.copyPoemButton.addEventListener('click', copyPoem);
  els.clearScrapbook.addEventListener('click', clearScrapbook);
  els.restoreFavorites.addEventListener('click', restoreFavorites);

  els.scrapbookGrid.addEventListener('click', (event) => {
    const action = event.target.closest('[data-action]');
    if (!action) return;
    const { action: kind, id } = action.dataset;
    if (kind === 'open') openPiece(id);
    if (kind === 'remove') removePiece(id);
  });

  els.scene.addEventListener('click', greet);
  els.scene.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      greet();
    }
  });
}

function init() {
  bindEvents();
  renderPromptIdeas();

  const params = new URLSearchParams(window.location.search);
  const queryTheme = params.get('theme');
  state.autoTheme = true;
  const clockContext = getClockContext();
  applyClockContext(clockContext, true);
  if (queryTheme === 'night' || queryTheme === 'day') {
    state.autoTheme = false;
    setTheme(queryTheme);
    updateClockChip();
  }

  window.setInterval(refreshClock, 30000);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshClock();
  });

  const stored = loadScrapbook();
  state.scrapbook = stored ?? makeFavorites();
  state.current = state.scrapbook[0] ?? null;

  if (!state.current) {
    const fallback = composePiece(DEFAULT_PROMPT, 'welcome-piece', { id: 'welcome-piece' });
    state.current = fallback;
  }

  applyPiece(state.current);
  renderScrapbook();
  setStatus('Pip is in the studio');
  setSpeech('I saved you the good chair. What shall we make?');
  document.documentElement.dataset.ready = 'true';
}

init();

window.__hearthlight = {
  get state() {
    return state;
  },
  getClockContext,
  makePiece,
  applyPiece,
  setTheme,
  toggleKeepCurrent,
};
