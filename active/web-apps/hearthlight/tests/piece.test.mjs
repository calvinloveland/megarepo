import test from 'node:test';
import assert from 'node:assert/strict';
import { cleanPrompt, composePiece, DEFAULT_PROMPT, MAX_PROMPT_LENGTH, PROMPT_IDEAS } from '../lib/piece.js';
import { SCENE_NAMES } from '../lib/core.js';
import { paletteCount } from '../lib/art.js';

test('cleanPrompt trims, collapses whitespace, caps length, and falls back', () => {
  assert.equal(cleanPrompt('  rain   on \n the roof  '), 'rain on the roof');
  assert.equal(cleanPrompt(''), DEFAULT_PROMPT);
  assert.equal(cleanPrompt('   '), DEFAULT_PROMPT);
  assert.equal(cleanPrompt(undefined), DEFAULT_PROMPT);
  const long = 'a'.repeat(MAX_PROMPT_LENGTH + 30);
  assert.equal(cleanPrompt(long).length, MAX_PROMPT_LENGTH);
});

test('composePiece is deterministic for a given prompt and nonce', () => {
  const a = composePiece('rain on the roof', 'fixed-nonce', { id: 'test-id' });
  const b = composePiece('rain on the roof', 'fixed-nonce', { id: 'test-id' });
  assert.deepEqual(a, b);
});

test('different nonces vary the piece when the prompt matches', () => {
  const titles = new Set();
  const palettes = new Set();
  const openings = new Set();
  for (let i = 0; i < 24; i += 1) {
    const piece = composePiece('tomato garden in July', `nonce-${i}`);
    titles.add(piece.title);
    palettes.add(piece.paletteIndex);
    openings.add(piece.poem.open.join('|'));
    assert.equal(piece.scene, 'garden');
    assert.ok(piece.paletteIndex >= 0 && piece.paletteIndex < paletteCount('garden'));
  }
  assert.ok(titles.size >= 2);
  assert.ok(palettes.size >= 2);
  assert.ok(openings.size >= 3);
});

test('pieces carry a complete poem, scene, palette, and stable id', () => {
  const piece = composePiece('first snow at the cottage', 7, { id: 'snow-1' });
  assert.equal(piece.id, 'snow-1');
  assert.equal(piece.scene, 'snow');
  assert.ok(SCENE_NAMES[piece.scene]);
  assert.equal(typeof piece.seed, 'number');
  assert.equal(piece.prompt, 'first snow at the cottage');
  assert.equal(piece.poem.open.length, 4);
  assert.equal(piece.poem.close.length, 4);
  assert.equal(piece.poem.couplet.length, 2);
  assert.ok(piece.paletteIndex >= 0 && piece.paletteIndex < paletteCount(piece.scene));
  const generated = composePiece('first snow at the cottage', 7);
  assert.match(generated.id, /^piece-[a-z0-9]+-\d+$/);
});

test('the five prompt chips plus the default all route to intended scenes', () => {
  assert.ok(PROMPT_IDEAS.length >= 6);
  const scenes = Object.fromEntries(
    ['rain on the roof', 'fireflies over the meadow', 'first snow at the cottage', 'tomato garden in July', 'golden October afternoon', 'low tide at the blue bay'].map(
      (prompt) => [prompt, composePiece(prompt, 0).scene],
    ),
  );
  assert.deepEqual(scenes, {
    'rain on the roof': 'rain',
    'fireflies over the meadow': 'night',
    'first snow at the cottage': 'snow',
    'tomato garden in July': 'garden',
    'golden October afternoon': 'autumn',
    'low tide at the blue bay': 'sea',
  });
  assert.equal(composePiece(DEFAULT_PROMPT, 0).scene, 'rain');
});

test('a rainbow prompt is allowed to keep its rainbow', () => {
  const piece = composePiece('a rainbow over the cozy cottage with a cat', 3);
  assert.equal(piece.scene, 'autumn');
});
