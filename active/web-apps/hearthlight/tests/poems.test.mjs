import test from 'node:test';
import assert from 'node:assert/strict';
import { POEMS, SIGNATURES, generatePoem } from '../lib/poems.js';
import { mulberry32 } from '../lib/core.js';

const EXPECTED_SCENES = ['rain', 'night', 'garden', 'snow', 'autumn', 'sea'];

test('every scene has a complete, well-formed rhyme book', () => {
  assert.deepEqual(Object.keys(POEMS).sort(), [...EXPECTED_SCENES].sort());
  for (const scene of EXPECTED_SCENES) {
    const book = POEMS[scene];
    assert.ok(book.titles.length >= 3, `${scene}: titles`);
    assert.ok(book.open.length >= 3, `${scene}: open stanzas`);
    assert.ok(book.close.length >= 3, `${scene}: closing stanzas`);
    assert.ok(book.couplets.length >= 3, `${scene}: couplets`);
    assert.ok(book.titles.every((t) => typeof t === 'string' && t.trim().length > 2), `${scene}: titles text`);
    for (const stanza of [...book.open, ...book.close]) {
      assert.equal(stanza.length, 4, `${scene}: stanza line count`);
      for (const line of stanza) {
        assert.equal(typeof line, 'string');
        assert.ok(line.trim().length > 10, `${scene}: line too short: ${line}`);
        assert.ok(line.length <= 78, `${scene}: line too long: ${line}`);
        assert.equal(line, line.trim());
      }
    }
    for (const couplet of book.couplets) {
      assert.equal(couplet.length, 2, `${scene}: couplet line count`);
      for (const line of couplet) assert.ok(line.length > 10 && line.length <= 78, `${scene}: ${line}`);
    }
  }
});

test('no duplicate lines within a scene', () => {
  for (const scene of EXPECTED_SCENES) {
    const book = POEMS[scene];
    const lines = [
      ...book.open.flat(),
      ...book.close.flat(),
      ...book.couplets.flat(),
    ];
    assert.equal(new Set(lines).size, lines.length, `${scene}: duplicate line`);
  }
});

test('titles are unique within each scene', () => {
  for (const scene of EXPECTED_SCENES) {
    const titles = POEMS[scene].titles;
    assert.equal(new Set(titles).size, titles.length, scene);
  }
});

test('generatePoem is deterministic and draws whole stanzas from the book', () => {
  for (const scene of EXPECTED_SCENES) {
    const a = generatePoem(scene, mulberry32(123));
    const b = generatePoem(scene, mulberry32(123));
    assert.deepEqual(a, b);
    const book = POEMS[scene];
    assert.ok(book.open.includes(a.open));
    assert.ok(book.close.includes(a.close));
    assert.ok(book.couplets.includes(a.couplet));
    assert.ok(SIGNATURES.includes(a.signature));
  }
});

test('repeated prompts have plenty of room to vary', () => {
  const openings = new Set();
  const couplets = new Set();
  for (let seed = 0; seed < 40; seed += 1) {
    const poem = generatePoem('rain', mulberry32(seed));
    openings.add(poem.open.join('|'));
    couplets.add(poem.couplet.join('|'));
  }
  assert.ok(openings.size >= 3, `only ${openings.size} openings`);
  assert.ok(couplets.size >= 3, `only ${couplets.size} couplets`);
});

test('unknown scenes fall back gracefully', () => {
  const poem = generatePoem('not-a-scene', mulberry32(5));
  assert.ok(POEMS.garden.open.includes(poem.open));
});
