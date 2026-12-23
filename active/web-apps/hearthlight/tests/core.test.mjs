import test from 'node:test';
import assert from 'node:assert/strict';
import { detectScene, hashString, mulberry32, pick, FALLBACK_SCENES, SCENE_NAMES } from '../lib/core.js';

test('hashString is stable and spreads similar strings', () => {
  assert.equal(hashString('rain on the roof'), hashString('rain on the roof'));
  assert.notEqual(hashString('rain on the roof'), hashString('rain on the roof!'));
  assert.equal(hashString(''), 0x811c9dc5);
  assert.ok(Number.isInteger(hashString('hearthlight')));
});

test('mulberry32 is deterministic and stays in [0, 1)', () => {
  const a = mulberry32(42);
  const b = mulberry32(42);
  for (let i = 0; i < 50; i += 1) {
    const value = a();
    assert.equal(value, b());
    assert.ok(value >= 0 && value < 1);
  }
  assert.notEqual(mulberry32(1)(), mulberry32(2)());
});

test('pick always returns a member of the list', () => {
  const rng = mulberry32(7);
  const items = ['a', 'b', 'c'];
  for (let i = 0; i < 30; i += 1) assert.ok(items.includes(pick(rng, items)));
});

test('prompt keywords route to the right scene', () => {
  const route = (prompt, rngSeed = 1) => detectScene(prompt, mulberry32(rngSeed));
  assert.equal(route('rain on the roof'), 'rain');
  assert.equal(route('a soft rainy afternoon'), 'rain');
  assert.equal(route('first snow at the cottage'), 'snow');
  assert.equal(route('low tide at the blue bay'), 'sea');
  assert.equal(route('tomato garden in July'), 'garden');
  assert.equal(route('golden October afternoon'), 'autumn');
  assert.equal(route('fireflies over the meadow'), 'night');
  assert.equal(route('firefly night'), 'night');
  assert.equal(route('moonlight and lanterns'), 'night');
});

test('rainbow is not mistaken for rain', () => {
  assert.equal(detectScene('a rainbow over the cozy cottage with a cat', mulberry32(1)), 'autumn');
});

test('unmatched prompts still land in a known scene', () => {
  for (let seed = 1; seed < 25; seed += 1) {
    const scene = detectScene('something small and kind', mulberry32(seed));
    assert.ok(SCENE_NAMES[scene], scene);
    assert.ok(FALLBACK_SCENES.includes(scene));
  }
});

test('scene detection is case-insensitive', () => {
  assert.equal(detectScene('RAIN ON THE ROOF', mulberry32(1)), 'rain');
  assert.equal(detectScene('First Snow', mulberry32(1)), 'snow');
});
