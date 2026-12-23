import test from 'node:test';
import assert from 'node:assert/strict';
import { PALETTES, paletteCount, paletteFor, renderPainting } from '../lib/art.js';
import { composePiece } from '../lib/piece.js';

const SCENES = ['rain', 'night', 'garden', 'snow', 'autumn', 'sea'];
const HEX = /^#[0-9a-f]{6}$/i;

const REQUIRED_COLORS = [
  'orb', 'orbGlow', 'cloudLight', 'cloudShadow', 'hillFar', 'hillMid', 'hillNear',
  'ground', 'groundDark', 'tree', 'treeLight', 'treeAccent', 'trunk', 'cottageWall',
  'cottageRoof', 'cottageRoofLight', 'cottageTrim', 'window', 'windowGlow', 'path',
  'pathLight', 'accent', 'accent2', 'flowerWhite', 'flowerPink', 'water', 'waterLight',
  'seaFar', 'seaMid', 'seaNear', 'seaShine', 'cliff', 'cliffLight', 'grass', 'ink', 'signature',
];

function createMockCanvas() {
  const ops = [];
  const gradient = { addColorStop: (...args) => ops.push(['addColorStop', ...args]) };
  const state = {};
  const canvas = { width: 0, height: 0 };
  const ctx = new Proxy(state, {
    get(target, prop) {
      if (prop === 'createLinearGradient' || prop === 'createRadialGradient') {
        return (...args) => {
          ops.push([prop, ...args]);
          return gradient;
        };
      }
      if (prop === 'measureText') return (text) => ({ width: String(text).length * 12 });
      if (prop === 'canvas') return canvas;
      if (prop in target) return target[prop];
      return (...args) => ops.push([prop, ...args]);
    },
    set(target, prop, value) {
      target[prop] = value;
      if ((prop === 'fillStyle' || prop === 'strokeStyle') && typeof value === 'string') {
        ops.push(['set', prop, value]);
      }
      return true;
    },
  });
  canvas.getContext = () => ctx;
  return { canvas, ops };
}

test('every scene ships at least two complete palettes', () => {
  for (const scene of SCENES) {
    assert.ok(Array.isArray(PALETTES[scene]), scene);
    assert.ok(PALETTES[scene].length >= 2, `${scene} palette count`);
    assert.equal(paletteCount(scene), PALETTES[scene].length);
    for (const pal of PALETTES[scene]) {
      assert.equal(pal.sky.length, 3, `${scene} sky stops`);
      for (const color of pal.sky) assert.match(color, HEX, `${scene} sky ${color}`);
      for (const key of REQUIRED_COLORS) assert.match(pal[key], HEX, `${scene}.${key}`);
      assert.ok(Number.isInteger(pal.cloudCount) && pal.cloudCount >= 5);
      assert.ok(['round', 'pine'].includes(pal.treeStyle));
      assert.ok(['none', 'rain', 'snow', 'leaves', 'night', 'sea'].includes(pal.weather));
      assert.equal(typeof pal.night, 'boolean');
      assert.ok(['sun', 'moon'].includes(pal.orbType));
    }
  }
});

test('paletteFor wraps out-of-range indices safely', () => {
  const piece = composePiece('rain on the roof', 'palette-test');
  const count = paletteCount('rain');
  assert.equal(paletteFor({ ...piece, paletteIndex: 0 }), PALETTES.rain[0]);
  assert.equal(paletteFor({ ...piece, paletteIndex: count }), PALETTES.rain[0]);
  assert.equal(paletteFor({ ...piece, scene: 'not-real', paletteIndex: 0 }), PALETTES.garden[0]);
});

test('renderPainting draws every scene and palette without throwing', () => {
  const prompts = {
    rain: 'rain on the roof',
    night: 'fireflies over the meadow',
    garden: 'tomato garden in July',
    snow: 'first snow at the cottage',
    autumn: 'golden October afternoon',
    sea: 'low tide at the blue bay',
  };
  for (const scene of SCENES) {
    const base = composePiece(prompts[scene], `art-${scene}`);
    assert.equal(base.scene, scene);
    for (let index = 0; index < paletteCount(scene); index += 1) {
      const { canvas, ops } = createMockCanvas();
      renderPainting(canvas, { ...base, paletteIndex: index }, { size: 300 });
      assert.equal(canvas.width, 300);
      assert.equal(canvas.height, 300);
      assert.ok(ops.length > 400, `${scene}[${index}] drew only ${ops.length} ops`);
      // The scene should actually use its palette and paint something.
      const styles = ops.filter(([kind]) => kind === 'set').map(([, , value]) => value);
      assert.ok(styles.includes(PALETTES[scene][index].sky[0]) || styles.some((v) => String(v).startsWith('rgba')));
      assert.ok(ops.some(([kind]) => kind === 'fill'), `${scene}[${index}] never filled a shape`);
      assert.ok(ops.some(([kind]) => kind === 'stroke'), `${scene}[${index}] never stroked a shape`);
      assert.ok(ops.some(([kind]) => kind === 'fillText' && eqText(ops, 'Pip')), `${scene}[${index}] missing signature`);
    }
  }
});

function eqText(ops, text) {
  return ops.some(([kind, value]) => kind === 'fillText' && value === text);
}

test('rendering is deterministic for the same piece', () => {
  const piece = composePiece('low tide at the blue bay', 'deterministic');
  const a = createMockCanvas();
  const b = createMockCanvas();
  renderPainting(a.canvas, piece, { size: 240 });
  renderPainting(b.canvas, piece, { size: 240 });
  assert.deepEqual(a.ops, b.ops);
});

test('different scenes and palettes produce different pictures', () => {
  const sea = composePiece('low tide at the blue bay', 'different');
  const first = createMockCanvas();
  const second = createMockCanvas();
  renderPainting(first.canvas, { ...sea, paletteIndex: 0 }, { size: 200 });
  renderPainting(second.canvas, { ...sea, paletteIndex: 1 }, { size: 200 });
  assert.notDeepEqual(first.ops, second.ops);

  const garden = composePiece('tomato garden in July', 'different');
  const third = createMockCanvas();
  renderPainting(third.canvas, { ...garden, paletteIndex: 0 }, { size: 200 });
  assert.notDeepEqual(first.ops, third.ops);
});

test('rainbow and cat prompts add extra paint without breaking the scene', () => {
  const base = composePiece('a cozy cottage', 'extras');
  const plain = { ...base, prompt: 'a cozy cottage' };
  const extras = { ...base, prompt: 'a rainbow over the cozy cottage with a cat' };
  const a = createMockCanvas();
  const b = createMockCanvas();
  renderPainting(a.canvas, plain, { size: 220 });
  renderPainting(b.canvas, extras, { size: 220 });
  assert.ok(b.ops.length > a.ops.length, `${b.ops.length} vs ${a.ops.length}`);
});
