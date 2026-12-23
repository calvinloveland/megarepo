import { hashString, mulberry32, randomBetween } from './core.js';

const BASE_PALETTE = {
  sky: ['#9CC8D8', '#C9E0DC', '#F7E5BE'],
  orb: '#FFE193',
  orbGlow: '#FFE193',
  orbType: 'sun',
  orbLow: false,
  cloudLight: '#FFF8EA',
  cloudShadow: '#C6C7C2',
  cloudCount: 7,
  hillFar: '#A9C0A0',
  hillMid: '#7FA27C',
  hillNear: '#57835F',
  ground: '#487756',
  groundDark: '#355D45',
  tree: '#3E6B4B',
  treeLight: '#60925F',
  treeAccent: '#EFA75A',
  trunk: '#5A3E2D',
  treeStyle: 'round',
  cottageWall: '#F3E3C2',
  cottageRoof: '#B9553F',
  cottageRoofLight: '#D16B50',
  cottageTrim: '#FFF4DE',
  window: '#F7D88A',
  windowGlow: '#F7D88A',
  path: '#D8BF98',
  pathLight: '#EFD9B4',
  accent: '#E36D5C',
  accent2: '#F4B64F',
  flowerWhite: '#FFF8EC',
  flowerPink: '#F1A8A0',
  water: '#486A78',
  waterLight: '#B4C7C8',
  seaFar: '#406B82',
  seaMid: '#2F5870',
  seaNear: '#23445B',
  seaShine: '#F3CFA0',
  cliff: '#5C5F4B',
  cliffLight: '#838468',
  grass: '#5E7A55',
  ink: '#263A35',
  signature: '#F7EAD4',
  weather: 'none',
  night: false,
};

const palette = (overrides) => ({ ...BASE_PALETTE, ...overrides });

export const PALETTES = {
  rain: [
    palette({
      sky: ['#5B6F86', '#8E9FAB', '#D9C2AE'],
      orb: '#F4D4A4',
      orbGlow: '#F4D4A4',
      cloudLight: '#CBD2D3',
      cloudShadow: '#788996',
      cloudCount: 10,
      hillFar: '#74898A',
      hillMid: '#536D68',
      hillNear: '#39544C',
      ground: '#2F4940',
      groundDark: '#243A33',
      tree: '#2C4B42',
      treeLight: '#476B5A',
      treeAccent: '#C97E55',
      cottageWall: '#EAD7BA',
      cottageRoof: '#874D3C',
      cottageRoofLight: '#A5634A',
      window: '#F7CE7E',
      windowGlow: '#F7CE7E',
      path: '#B79C7A',
      pathLight: '#D0B690',
      accent: '#D98B61',
      accent2: '#F2D39D',
      flowerWhite: '#F6EFE3',
      flowerPink: '#E3A39A',
      water: '#5C7782',
      waterLight: '#A8BEC4',
      ink: '#28363C',
      signature: '#EDE2CF',
      weather: 'rain',
    }),
    palette({
      sky: ['#6F8177', '#B1BAA6', '#EAD6B4'],
      orb: '#F5D7AA',
      orbGlow: '#F5D7AA',
      cloudLight: '#DDE0D1',
      cloudShadow: '#7E8D82',
      cloudCount: 9,
      hillFar: '#809585',
      hillMid: '#637C6C',
      hillNear: '#476254',
      ground: '#3A5447',
      groundDark: '#2C4338',
      tree: '#35584B',
      treeLight: '#557B66',
      treeAccent: '#D2945C',
      cottageWall: '#EDE0C8',
      cottageRoof: '#7F4A3B',
      cottageRoofLight: '#9B624D',
      window: '#FFD181',
      windowGlow: '#FFD181',
      path: '#BCA27C',
      pathLight: '#D8C09A',
      accent: '#DC8B65',
      accent2: '#F3D8A5',
      water: '#5B7776',
      waterLight: '#AFC1BA',
      ink: '#29382F',
      signature: '#F1E7D3',
      weather: 'rain',
    }),
  ],
  night: [
    palette({
      sky: ['#131936', '#282F5A', '#5A4E79'],
      orb: '#F6E7C1',
      orbGlow: '#F6E7C1',
      orbType: 'moon',
      cloudLight: '#6B6792',
      cloudShadow: '#2C2F5D',
      cloudCount: 7,
      hillFar: '#253250',
      hillMid: '#1B2740',
      hillNear: '#111A2E',
      ground: '#0F1728',
      groundDark: '#0A101D',
      tree: '#0D1629',
      treeLight: '#1C2B46',
      treeAccent: '#E6C578',
      treeStyle: 'pine',
      cottageWall: '#D9C9AF',
      cottageRoof: '#5C3D44',
      cottageRoofLight: '#76515A',
      window: '#FFCE71',
      windowGlow: '#FFC166',
      path: '#6D6E88',
      pathLight: '#8B88A0',
      accent: '#F4D67A',
      accent2: '#F0A46B',
      flowerWhite: '#EDE4D5',
      flowerPink: '#D998A0',
      water: '#2B3A5A',
      waterLight: '#8B91B0',
      ink: '#0D1220',
      signature: '#F5E7CC',
      weather: 'night',
      night: true,
    }),
    palette({
      sky: ['#251B3D', '#4A2D58', '#9F6474'],
      orb: '#FBE7C4',
      orbGlow: '#FBE7C4',
      orbType: 'moon',
      cloudLight: '#75547E',
      cloudShadow: '#3A264B',
      cloudCount: 6,
      hillFar: '#342B4E',
      hillMid: '#251F3B',
      hillNear: '#18152B',
      ground: '#141225',
      groundDark: '#0D0C1B',
      tree: '#141228',
      treeLight: '#26203F',
      treeAccent: '#F6DA8E',
      treeStyle: 'pine',
      cottageWall: '#DDCDB8',
      cottageRoof: '#583B4D',
      cottageRoofLight: '#7B5367',
      window: '#FFD27F',
      windowGlow: '#FFC06F',
      path: '#716C88',
      pathLight: '#938AA5',
      accent: '#F6D98C',
      accent2: '#F2A67B',
      water: '#2F2A4B',
      waterLight: '#A292AE',
      ink: '#120E1F',
      signature: '#F8E9D6',
      weather: 'night',
      night: true,
    }),
  ],
  garden: [
    palette({}),
    palette({
      sky: ['#7AB3CB', '#D3DFC8', '#F7D49F'],
      orb: '#FFE6A6',
      orbGlow: '#FFE6A6',
      cloudLight: '#FFF4DC',
      cloudShadow: '#C9BFA8',
      hillFar: '#B4BE8C',
      hillMid: '#87A06F',
      hillNear: '#668451',
      ground: '#5A7B4B',
      groundDark: '#446239',
      tree: '#47733F',
      treeLight: '#739C4E',
      treeAccent: '#E8A34B',
      cottageWall: '#F6E6C5',
      cottageRoof: '#B4543D',
      cottageRoofLight: '#D16A4E',
      window: '#FFD583',
      windowGlow: '#FFD583',
      path: '#DEBF8C',
      pathLight: '#F1D7AA',
      accent: '#E56C5C',
      accent2: '#F4C95D',
      flowerWhite: '#FFF7E6',
      flowerPink: '#F2A0A4',
      ink: '#30442B',
      signature: '#FBF0DA',
      weather: 'none',
    }),
  ],
  snow: [
    palette({
      sky: ['#4B577E', '#8E95B3', '#E8CBC0'],
      orb: '#F9E7C1',
      orbGlow: '#F9E7C1',
      orbLow: true,
      cloudLight: '#D8D6DF',
      cloudShadow: '#7B84A2',
      cloudCount: 7,
      hillFar: '#D8DFE7',
      hillMid: '#B7C4D3',
      hillNear: '#90A4B6',
      ground: '#F1F1EE',
      groundDark: '#D2DBE5',
      tree: '#335257',
      treeLight: '#507378',
      treeAccent: '#E9EFF2',
      treeStyle: 'pine',
      cottageWall: '#E8DAC5',
      cottageRoof: '#7B4B43',
      cottageRoofLight: '#9A655B',
      window: '#FFD27F',
      windowGlow: '#FFD17C',
      path: '#AAB7C7',
      pathLight: '#C9D3DF',
      accent: '#D86A55',
      accent2: '#F2CB83',
      flowerWhite: '#F7F4EF',
      flowerPink: '#DCA6A6',
      water: '#6A7D95',
      waterLight: '#D5DEE8',
      ink: '#273346',
      signature: '#F8EFE2',
      weather: 'snow',
    }),
    palette({
      sky: ['#9FBCCB', '#D4E1E3', '#F5E7D6'],
      orb: '#FFF2D2',
      orbGlow: '#FFF2D2',
      orbLow: true,
      cloudLight: '#FBF8F2',
      cloudShadow: '#C6D2D6',
      cloudCount: 7,
      hillFar: '#E9EDF0',
      hillMid: '#D4DEE5',
      hillNear: '#B8C9D4',
      ground: '#F8F6F1',
      groundDark: '#DCE4EA',
      tree: '#3B5A5C',
      treeLight: '#638385',
      treeAccent: '#F0F4F5',
      treeStyle: 'pine',
      cottageWall: '#F2E5D0',
      cottageRoof: '#A25543',
      cottageRoofLight: '#C06D57',
      window: '#FFD68A',
      windowGlow: '#FFD68A',
      path: '#C3CEDA',
      pathLight: '#E0E6EC',
      accent: '#D96852',
      accent2: '#F5D58E',
      flowerWhite: '#FBF8F2',
      flowerPink: '#E1B5B0',
      water: '#7D9AA8',
      waterLight: '#DDE8EC',
      ink: '#2B3A43',
      signature: '#FBF2E3',
      weather: 'snow',
    }),
  ],
  autumn: [
    palette({
      sky: ['#C87B56', '#E7AE7B', '#F8DCA6'],
      orb: '#FFE6A9',
      orbGlow: '#FFE6A9',
      cloudLight: '#F7DEC4',
      cloudShadow: '#C58B69',
      cloudCount: 8,
      hillFar: '#B36E55',
      hillMid: '#8B5243',
      hillNear: '#693E33',
      ground: '#6E4534',
      groundDark: '#543127',
      tree: '#A3482F',
      treeLight: '#E09544',
      treeAccent: '#F2C15C',
      cottageWall: '#F2E2C6',
      cottageRoof: '#7A4034',
      cottageRoofLight: '#9D5541',
      window: '#FFD07D',
      windowGlow: '#FFCB73',
      path: '#C29A72',
      pathLight: '#DAB891',
      accent: '#DA5B3F',
      accent2: '#EFB653',
      flowerWhite: '#F7EBDD',
      flowerPink: '#E9A090',
      water: '#8D6A5A',
      waterLight: '#F3C79A',
      ink: '#3A2620',
      signature: '#F7E7CF',
      weather: 'leaves',
    }),
    palette({
      sky: ['#7B6A8E', '#C38B8E', '#F3C18F'],
      orb: '#FFE0A8',
      orbGlow: '#FFE0A8',
      orbLow: true,
      cloudLight: '#F2CDBD',
      cloudShadow: '#9E738B',
      cloudCount: 7,
      hillFar: '#A15E55',
      hillMid: '#79433F',
      hillNear: '#5A3332',
      ground: '#5C3C38',
      groundDark: '#452B29',
      tree: '#944333',
      treeLight: '#D77E4C',
      treeAccent: '#F2C97B',
      cottageWall: '#F0DFC8',
      cottageRoof: '#703E45',
      cottageRoofLight: '#92575B',
      window: '#FFD584',
      windowGlow: '#FFD07A',
      path: '#B89078',
      pathLight: '#D3B39D',
      accent: '#D96A4D',
      accent2: '#F3C56E',
      flowerWhite: '#F7E8DC',
      flowerPink: '#E5A0A0',
      water: '#755A62',
      waterLight: '#F1C6A4',
      ink: '#33242C',
      signature: '#F9E9D8',
      weather: 'leaves',
    }),
  ],
  sea: [
    palette({
      sky: ['#60799E', '#D08D8D', '#F7C48E'],
      orb: '#FFE1A4',
      orbGlow: '#FFE1A4',
      orbLow: true,
      cloudLight: '#F5CFB7',
      cloudShadow: '#9C6C82',
      cloudCount: 6,
      hillFar: '#9B7F86',
      hillMid: '#765E6A',
      tree: '#3F4B3F',
      treeLight: '#68765A',
      treeAccent: '#EAB06B',
      cottageWall: '#F1E0C4',
      cottageRoof: '#8A4A3D',
      cottageRoofLight: '#A6634F',
      window: '#FFCE78',
      windowGlow: '#FFCE78',
      path: '#C0A07B',
      pathLight: '#D8BC97',
      accent: '#F4CFA0',
      accent2: '#E8795C',
      flowerWhite: '#F9EFE3',
      flowerPink: '#E9A1A1',
      seaFar: '#6A738F',
      seaMid: '#405F7E',
      seaNear: '#29465F',
      seaShine: '#F5C694',
      cliff: '#5B5B47',
      cliffLight: '#807D5C',
      grass: '#6D7B50',
      ink: '#273245',
      signature: '#F9E8D0',
      weather: 'sea',
    }),
    palette({
      sky: ['#78B4C6', '#C1DDD7', '#F5E1BD'],
      orb: '#FFF0C4',
      orbGlow: '#FFF0C4',
      orbLow: true,
      cloudLight: '#FBF5E8',
      cloudShadow: '#B7CBC8',
      cloudCount: 6,
      hillFar: '#8BA7A6',
      hillMid: '#6B8A8B',
      tree: '#3A5948',
      treeLight: '#5E8264',
      treeAccent: '#EFB36B',
      cottageWall: '#F4E7CF',
      cottageRoof: '#95503E',
      cottageRoofLight: '#B56B55',
      window: '#FFD68A',
      windowGlow: '#FFD68A',
      path: '#C9AE88',
      pathLight: '#E0C9A6',
      accent: '#E8745B',
      accent2: '#F5D489',
      flowerWhite: '#FCF6EA',
      flowerPink: '#EBA9A5',
      seaFar: '#4E8B99',
      seaMid: '#3B7787',
      seaNear: '#2E6172',
      seaShine: '#F3E3B9',
      cliff: '#6C735C',
      cliffLight: '#969A7C',
      grass: '#6E8A58',
      ink: '#253743',
      signature: '#FBF1DE',
      weather: 'sea',
    }),
  ],
};

export function paletteCount(scene) {
  return (PALETTES[scene] ?? PALETTES.garden).length;
}

export function paletteFor(piece) {
  const options = PALETTES[piece.scene] ?? PALETTES.garden;
  return options[piece.paletteIndex % options.length];
}

function parseHex(hex) {
  const raw = String(hex).replace('#', '');
  const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw;
  const value = Number.parseInt(full, 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

function rgba(hex, alpha = 1) {
  const [r, g, b] = parseHex(hex);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function mix(hexA, hexB, t) {
  const a = parseHex(hexA);
  const b = parseHex(hexB);
  const channels = a.map((channel, i) => Math.round(channel + (b[i] - channel) * t));
  return `#${channels.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
}

function shade(hex, amount) {
  return amount < 0 ? mix(hex, '#000000', Math.abs(amount)) : mix(hex, '#ffffff', amount);
}

function roundRectPath(ctx, x, y, w, h, radius) {
  const r = Math.min(radius, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

function ellipse(ctx, x, y, rx, ry, rotation = 0) {
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry, rotation, 0, Math.PI * 2);
}

function drawHeart(ctx, x, y, size, color) {
  ctx.save();
  ctx.translate(x, y);
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(0, size * 0.35);
  ctx.bezierCurveTo(-size, -size * 0.3, -size * 0.5, -size * 1.1, 0, -size * 0.45);
  ctx.bezierCurveTo(size * 0.5, -size * 1.1, size, -size * 0.3, 0, size * 0.35);
  ctx.fill();
  ctx.restore();
}

function drawSky(ctx, W, pal, bottom = 640) {
  const gradient = ctx.createLinearGradient(0, 0, 0, bottom);
  gradient.addColorStop(0, pal.sky[0]);
  gradient.addColorStop(0.58, pal.sky[1]);
  gradient.addColorStop(1, pal.sky[2]);
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, W, bottom + 60);
}

function drawOrb(ctx, x, y, radius, pal) {
  const glowRadius = radius * (pal.night ? 5.2 : 4.4);
  const glow = ctx.createRadialGradient(x, y, radius * 0.15, x, y, glowRadius);
  glow.addColorStop(0, rgba(pal.orbGlow, pal.night ? 0.55 : 0.48));
  glow.addColorStop(0.35, rgba(pal.orbGlow, pal.night ? 0.2 : 0.18));
  glow.addColorStop(1, rgba(pal.orbGlow, 0));
  ctx.fillStyle = glow;
  ctx.fillRect(x - glowRadius, y - glowRadius, glowRadius * 2, glowRadius * 2);

  ctx.save();
  ctx.fillStyle = pal.orb;
  ellipse(ctx, x, y, radius, radius);
  ctx.fill();
  if (pal.orbType === 'moon') {
    ctx.globalAlpha = 0.12;
    ctx.fillStyle = pal.ink;
    for (const [dx, dy, r] of [[-0.3, -0.22, 0.24], [0.26, 0.12, 0.18], [-0.08, 0.34, 0.14], [0.38, -0.28, 0.1]]) {
      ellipse(ctx, x + dx * radius, y + dy * radius, r * radius, r * radius);
      ctx.fill();
    }
  } else {
    ctx.globalAlpha = 0.4;
    ellipse(ctx, x - radius * 0.18, y - radius * 0.2, radius * 0.66, radius * 0.66);
    ctx.fillStyle = shade(pal.orb, 0.3);
    ctx.fill();
  }
  ctx.restore();
}

function drawStars(ctx, W, horizon, rng, pal) {
  ctx.save();
  for (let i = 0; i < 130; i += 1) {
    const x = rng() * W;
    const y = rng() * horizon * 0.9;
    const size = 0.5 + rng() * rng() * 2.2;
    ctx.globalAlpha = 0.35 + rng() * 0.6;
    ctx.fillStyle = rng() > 0.22 ? '#FFF3D2' : '#DCE7FF';
    ellipse(ctx, x, y, size, size);
    ctx.fill();
  }
  ctx.globalAlpha = 0.8;
  ctx.strokeStyle = '#FFF4D6';
  ctx.lineWidth = 1.3;
  ctx.lineCap = 'round';
  for (let i = 0; i < 8; i += 1) {
    const x = rng() * W;
    const y = 40 + rng() * horizon * 0.55;
    const r = 4 + rng() * 5;
    ctx.beginPath();
    ctx.moveTo(x - r, y);
    ctx.lineTo(x + r, y);
    ctx.moveTo(x, y - r);
    ctx.lineTo(x, y + r);
    ctx.stroke();
  }
  ctx.restore();
}

function cloudBlobPath(ctx, blobs, yOffset = 0, scaleX = 1, scaleY = 1) {
  ctx.beginPath();
  for (const blob of blobs) {
    const x = blob.x;
    const y = blob.y + yOffset;
    const rx = blob.rx * scaleX;
    const ry = blob.ry * scaleY;
    ctx.moveTo(x + rx, y);
    ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
  }
}

function drawCloud(ctx, cx, cy, scale, pal, rng) {
  const count = 5 + Math.floor(rng() * 3);
  const blobs = [];
  for (let i = 0; i < count; i += 1) {
    const t = count === 1 ? 0.5 : i / (count - 1);
    const arch = Math.sin(t * Math.PI);
    const rx = (27 + rng() * 24 + arch * 16) * scale;
    const ry = (14 + rng() * 9 + arch * 7) * scale;
    blobs.push({
      x: cx + (t - 0.5) * 150 * scale + (rng() - 0.5) * 18 * scale,
      y: cy - arch * 22 * scale + (rng() - 0.5) * 10 * scale,
      rx,
      ry,
    });
  }
  ctx.save();
  ctx.fillStyle = rgba(pal.cloudShadow, pal.night ? 0.72 : 0.58);
  cloudBlobPath(ctx, blobs, 7 * scale, 1, 0.9);
  ctx.fill();

  ctx.fillStyle = rgba(pal.cloudLight, pal.night ? 0.46 : 0.8);
  cloudBlobPath(ctx, blobs, 0, 0.94, 0.82);
  ctx.fill();

  ctx.fillStyle = rgba(pal.cloudLight, pal.night ? 0.22 : 0.42);
  cloudBlobPath(ctx, blobs.slice(1, Math.max(2, count - 1)), -7 * scale, 0.62, 0.55);
  ctx.fill();
  ctx.restore();
}

function drawClouds(ctx, W, pal, rng, maxY = 390) {
  const count = pal.cloudCount;
  for (let i = 0; i < count; i += 1) {
    const x = -40 + (i + rng() * 0.8) * (W + 80) / count;
    const y = 85 + rng() * (maxY - 85);
    const scale = 0.55 + rng() * (pal.weather === 'rain' ? 0.85 : 0.72);
    drawCloud(ctx, x, y, scale, pal, rng);
  }
}

function waveHill(ctx, W, baseY, amplitude, phase, color, bottomY = 900) {
  const gradient = ctx.createLinearGradient(0, baseY - amplitude, 0, baseY + 220);
  gradient.addColorStop(0, shade(color, 0.08));
  gradient.addColorStop(1, shade(color, -0.14));
  ctx.beginPath();
  ctx.moveTo(0, bottomY);
  ctx.lineTo(0, baseY + Math.sin(phase) * amplitude * 0.4);
  for (let x = 0; x <= W + 20; x += 20) {
    const y = baseY + Math.sin(x * 0.007 + phase) * amplitude + Math.sin(x * 0.019 + phase * 1.7) * amplitude * 0.32;
    ctx.lineTo(x, y);
  }
  ctx.lineTo(W, bottomY);
  ctx.closePath();
  ctx.fillStyle = gradient;
  ctx.fill();
}

function drawHills(ctx, W, pal, rng) {
  const phase = rng() * Math.PI * 2;
  waveHill(ctx, W, 552, 38, phase, pal.hillFar, 900);
  waveHill(ctx, W, 618, 32, phase + 1.3, pal.hillMid, 900);
  waveHill(ctx, W, 678, 24, phase + 2.4, pal.hillNear, 900);

  // A soft band of haze where the far hills meet the sky.
  const haze = ctx.createLinearGradient(0, 505, 0, 610);
  haze.addColorStop(0, rgba(pal.sky[2], 0));
  haze.addColorStop(0.55, rgba(pal.sky[2], pal.night ? 0.12 : 0.2));
  haze.addColorStop(1, rgba(pal.sky[2], 0));
  ctx.fillStyle = haze;
  ctx.fillRect(0, 500, W, 120);
}

function drawGround(ctx, W, pal, rng) {
  const phase = rng() * 6;
  const gradient = ctx.createLinearGradient(0, 640, 0, 900);
  gradient.addColorStop(0, pal.ground);
  gradient.addColorStop(1, pal.groundDark);
  ctx.beginPath();
  ctx.moveTo(0, 900);
  ctx.lineTo(0, 690);
  for (let x = 0; x <= W + 20; x += 24) {
    const y = 678 + Math.sin(x * 0.011 + phase) * 16 + Math.sin(x * 0.025 + phase) * 6;
    ctx.lineTo(x, y);
  }
  ctx.lineTo(W, 900);
  ctx.closePath();
  ctx.fillStyle = gradient;
  ctx.fill();

  ctx.strokeStyle = rgba(pal.cloudLight, 0.14);
  ctx.lineWidth = 3;
  ctx.beginPath();
  for (let x = 0; x <= W + 20; x += 24) {
    const y = 678 + Math.sin(x * 0.011 + phase) * 16 + Math.sin(x * 0.025 + phase) * 6;
    if (x === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
}

function drawPath(ctx, startX, startY, bottomX, pal) {
  ctx.save();
  ctx.beginPath();
  ctx.moveTo(startX - 12, startY);
  ctx.bezierCurveTo(startX - 52, startY + 100, bottomX - 150, 790, bottomX - 106, 900);
  ctx.lineTo(bottomX + 106, 900);
  ctx.bezierCurveTo(bottomX + 130, 790, startX + 52, startY + 100, startX + 12, startY);
  ctx.closePath();
  ctx.fillStyle = rgba(pal.path, 0.86);
  ctx.fill();

  ctx.beginPath();
  ctx.moveTo(startX - 5, startY);
  ctx.bezierCurveTo(startX - 28, startY + 110, bottomX - 76, 795, bottomX - 44, 900);
  ctx.lineTo(bottomX + 36, 900);
  ctx.bezierCurveTo(bottomX + 62, 795, startX + 25, startY + 110, startX + 5, startY);
  ctx.closePath();
  ctx.fillStyle = rgba(pal.pathLight, 0.38);
  ctx.fill();

  // Stepping stones close to the door.
  for (let i = 0; i < 4; i += 1) {
    const y = startY + 18 + i * 22;
    const x = startX + Math.sin(i * 1.7) * 11;
    ctx.globalAlpha = 0.32 + i * 0.08;
    ctx.fillStyle = pal.pathLight;
    ellipse(ctx, x, y, 11 - i * 1.4, 4.2 - i * 0.3, -0.12 + i * 0.08);
    ctx.fill();
  }
  ctx.restore();
}

function drawCottage(ctx, x, baseY, scale, pal, rng, extras = {}) {
  const snowy = pal.weather === 'snow';
  ctx.save();
  ctx.translate(x, baseY);
  ctx.scale(scale, scale);

  // Grounding shadow.
  ctx.fillStyle = rgba(pal.ink, 0.24);
  ellipse(ctx, 0, 4, 88, 14);
  ctx.fill();

  // Chimney behind the roof.
  ctx.fillStyle = mix(pal.cottageRoof, pal.ink, 0.18);
  roundRectPath(ctx, 27, -194, 22, 66, 3);
  ctx.fill();
  ctx.fillStyle = pal.cottageRoof;
  roundRectPath(ctx, 22, -198, 32, 11, 3);
  ctx.fill();
  if (snowy) {
    ctx.fillStyle = pal.cottageTrim;
    roundRectPath(ctx, 20, -204, 36, 8, 4);
    ctx.fill();
  }

  // Smoke curls.
  for (let i = 0; i < 6; i += 1) {
    const sx = 41 + i * 11 + Math.sin(i * 1.4) * 5;
    const sy = -218 - i * 19;
    const sr = 7 + i * 4.2;
    ctx.fillStyle = rgba(pal.cloudLight, Math.max(0.04, 0.26 - i * 0.036));
    ellipse(ctx, sx, sy, sr, sr * 0.82);
    ctx.fill();
  }

  // Walls.
  roundRectPath(ctx, -64, -88, 128, 88, 7);
  ctx.fillStyle = pal.cottageWall;
  ctx.fill();
  const wallShade = ctx.createLinearGradient(-64, 0, 64, 0);
  wallShade.addColorStop(0, rgba(pal.cloudLight, 0.22));
  wallShade.addColorStop(0.55, rgba(pal.cloudLight, 0));
  wallShade.addColorStop(1, rgba(pal.ink, 0.12));
  ctx.fillStyle = wallShade;
  roundRectPath(ctx, -64, -88, 128, 88, 7);
  ctx.fill();
  ctx.strokeStyle = rgba(pal.ink, 0.28);
  ctx.lineWidth = 2;
  ctx.stroke();

  // Warm halo around the windows at night and on gray days.
  const glowStrength = pal.night ? 0.46 : pal.weather === 'rain' || pal.weather === 'snow' ? 0.34 : 0.2;
  for (const [gx, gy, gr] of [[-42, -56, 58], [41, -56, 58], [0, -118, 36]]) {
    const halo = ctx.createRadialGradient(gx, gy, 3, gx, gy, gr);
    halo.addColorStop(0, rgba(pal.windowGlow, glowStrength));
    halo.addColorStop(0.45, rgba(pal.windowGlow, glowStrength * 0.35));
    halo.addColorStop(1, rgba(pal.windowGlow, 0));
    ctx.fillStyle = halo;
    ctx.fillRect(gx - gr, gy - gr, gr * 2, gr * 2);
  }

  // Door.
  roundRectPath(ctx, -19, -52, 38, 52, 17);
  ctx.fillStyle = mix('#5E3B2A', pal.cottageRoof, 0.25);
  ctx.fill();
  ctx.strokeStyle = pal.cottageTrim;
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.strokeStyle = rgba(pal.ink, 0.2);
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(0, -46);
  ctx.lineTo(0, -4);
  ctx.moveTo(-13, -28);
  ctx.lineTo(13, -28);
  ctx.stroke();
  ctx.fillStyle = pal.accent2;
  ellipse(ctx, 10, -27, 2.8, 2.8);
  ctx.fill();

  // Door step.
  ctx.fillStyle = shade(pal.path, -0.1);
  ellipse(ctx, 0, 3, 28, 7);
  ctx.fill();

  // Windows.
  const windowCoords = [[-42, -67], [41, -67]];
  for (const [wx, wy] of windowCoords) {
    roundRectPath(ctx, wx - 13, wy - 13, 26, 26, 4);
    ctx.fillStyle = pal.window;
    ctx.fill();
    const pane = ctx.createLinearGradient(wx - 13, wy - 13, wx + 13, wy + 13);
    pane.addColorStop(0, rgba('#FFFFFF', 0.42));
    pane.addColorStop(0.48, rgba(pal.window, 0));
    pane.addColorStop(1, rgba(pal.accent, 0.26));
    ctx.fillStyle = pane;
    roundRectPath(ctx, wx - 13, wy - 13, 26, 26, 4);
    ctx.fill();
    ctx.strokeStyle = pal.cottageTrim;
    ctx.lineWidth = 3.4;
    roundRectPath(ctx, wx - 13, wy - 13, 26, 26, 4);
    ctx.stroke();
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(wx, wy - 13);
    ctx.lineTo(wx, wy + 13);
    ctx.moveTo(wx - 13, wy);
    ctx.lineTo(wx + 13, wy);
    ctx.stroke();

    if (pal.weather !== 'snow' && extras.flowers !== false) {
      ctx.fillStyle = mix(pal.trunk, pal.cottageRoof, 0.3);
      roundRectPath(ctx, wx - 15, wy + 13, 30, 6, 2);
      ctx.fill();
      const petalColors = [pal.accent, pal.flowerPink, pal.flowerWhite, pal.accent2];
      for (let i = 0; i < 5; i += 1) {
        ctx.fillStyle = petalColors[i % petalColors.length];
        ellipse(ctx, wx - 11 + i * 5.4, wy + 11 + (i % 2) * 1.5, 2.2, 2.2);
        ctx.fill();
        ctx.fillStyle = pal.treeLight;
        ellipse(ctx, wx - 10 + i * 5.4, wy + 14, 1.4, 2.4);
        ctx.fill();
      }
    }
  }

  // Attic round window.
  ctx.fillStyle = pal.window;
  ellipse(ctx, 0, -120, 9.5, 9.5);
  ctx.fill();
  if (pal.night) {
    ctx.fillStyle = rgba(pal.windowGlow, 0.5);
    ellipse(ctx, 0, -120, 14, 14);
    ctx.fill();
    ctx.fillStyle = pal.window;
    ellipse(ctx, 0, -120, 8.5, 8.5);
    ctx.fill();
  }
  ctx.strokeStyle = pal.cottageTrim;
  ctx.lineWidth = 2.8;
  ellipse(ctx, 0, -120, 9.5, 9.5);
  ctx.stroke();
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(-9.5, -120);
  ctx.lineTo(9.5, -120);
  ctx.moveTo(0, -129.5);
  ctx.lineTo(0, -110.5);
  ctx.stroke();

  // Roof.
  ctx.beginPath();
  ctx.moveTo(-89, -82);
  ctx.quadraticCurveTo(-72, -110, -54, -132);
  ctx.quadraticCurveTo(-29, -154, 0, -158);
  ctx.quadraticCurveTo(29, -154, 54, -132);
  ctx.quadraticCurveTo(72, -110, 89, -82);
  ctx.quadraticCurveTo(62, -76, 34, -88);
  ctx.lineTo(-34, -88);
  ctx.quadraticCurveTo(-62, -76, -89, -82);
  ctx.closePath();
  const roofGradient = ctx.createLinearGradient(-70, -155, 70, -80);
  roofGradient.addColorStop(0, shade(pal.cottageRoof, 0.13));
  roofGradient.addColorStop(0.55, pal.cottageRoof);
  roofGradient.addColorStop(1, shade(pal.cottageRoof, -0.18));
  ctx.fillStyle = roofGradient;
  ctx.fill();
  ctx.strokeStyle = rgba(pal.ink, 0.3);
  ctx.lineWidth = 2.2;
  ctx.stroke();

  // Thatch / shingle arcs.
  ctx.save();
  ctx.strokeStyle = rgba(pal.cottageRoofLight, 0.5);
  ctx.lineWidth = 3.2;
  ctx.lineCap = 'round';
  for (let i = -4; i <= 4; i += 1) {
    ctx.beginPath();
    ctx.moveTo(i * 9, -148 + Math.abs(i) * 4.5);
    ctx.quadraticCurveTo(i * 15.5, -116, i * 21, -85);
    ctx.stroke();
  }
  ctx.strokeStyle = rgba(shade(pal.cottageRoof, -0.3), 0.36);
  ctx.lineWidth = 2.2;
  for (let i = -3; i <= 3; i += 1) {
    ctx.beginPath();
    ctx.moveTo(i * 16 + 7, -142 + Math.abs(i) * 3);
    ctx.quadraticCurveTo(i * 20 + 7, -112, i * 24 + 7, -86);
    ctx.stroke();
  }
  ctx.restore();

  // Eave shadow.
  ctx.strokeStyle = rgba(shade(pal.cottageRoof, -0.35), 0.62);
  ctx.lineWidth = 5;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(-84, -83);
  ctx.quadraticCurveTo(-60, -78, -34, -88);
  ctx.moveTo(34, -88);
  ctx.quadraticCurveTo(60, -78, 84, -83);
  ctx.stroke();

  if (snowy) {
    ctx.strokeStyle = rgba(pal.cottageTrim, 0.96);
    ctx.lineWidth = 9;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(-69, -111);
    ctx.quadraticCurveTo(-28, -155, 0, -159);
    ctx.quadraticCurveTo(28, -155, 69, -111);
    ctx.stroke();
    ctx.strokeStyle = rgba(pal.cloudLight, 0.9);
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(-90, -83);
    ctx.quadraticCurveTo(-60, -78, -34, -89);
    ctx.moveTo(34, -89);
    ctx.quadraticCurveTo(60, -78, 90, -83);
    ctx.stroke();
  }

  // A tiny trail of chimney smoke highlight for daylight palettes.
  if (!pal.night && !pal.weather.includes('rain')) {
    ctx.fillStyle = rgba(pal.cloudLight, 0.3);
    ellipse(ctx, 42, -212, 8, 7);
    ctx.fill();
  }
  ctx.restore();
}

function drawRoundTree(ctx, x, baseY, scale, pal, rng, blossom = false) {
  ctx.save();
  ctx.translate(x, baseY);
  ctx.scale(scale, scale);

  ctx.fillStyle = rgba(pal.ink, 0.2);
  ellipse(ctx, 0, 2, 48, 11);
  ctx.fill();

  ctx.strokeStyle = mix(pal.trunk, pal.ink, 0.12);
  ctx.lineWidth = 11;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.quadraticCurveTo(-4, -38, 2, -76);
  ctx.stroke();
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(1, -46);
  ctx.quadraticCurveTo(-18, -64, -28, -84);
  ctx.moveTo(2, -52);
  ctx.quadraticCurveTo(20, -68, 27, -88);
  ctx.stroke();

  const blobs = [];
  const count = 8;
  for (let i = 0; i < count; i += 1) {
    const angle = (i / count) * Math.PI * 2 + rng() * 0.5;
    const distance = 24 + rng() * 26;
    blobs.push({
      x: Math.cos(angle) * distance * 0.95,
      y: -102 + Math.sin(angle) * distance * 0.72,
      r: 23 + rng() * 15,
      tone: rng(),
    });
  }
  blobs.push({ x: 0, y: -108, r: 38, tone: rng() });

  const isAutumn = pal.weather === 'leaves';
  const isNight = pal.night;

  // Shadow mass.
  ctx.fillStyle = rgba(isNight ? pal.hillNear : shade(pal.tree, -0.24), 0.85);
  for (const blob of blobs) {
    ellipse(ctx, blob.x + 5, blob.y + 8, blob.r, blob.r * 0.88);
    ctx.fill();
  }

  // Main foliage.
  for (const blob of blobs) {
    let color = pal.tree;
    if (isAutumn) color = blob.tone > 0.62 ? pal.treeAccent : blob.tone > 0.28 ? pal.treeLight : pal.tree;
    else if (blob.tone > 0.68) color = pal.treeLight;
    else if (blob.tone < 0.16) color = shade(pal.tree, -0.12);
    ctx.fillStyle = color;
    ellipse(ctx, blob.x, blob.y, blob.r, blob.r * 0.9);
    ctx.fill();
  }

  // Sunlit crowns.
  for (const blob of blobs) {
    ctx.fillStyle = rgba(isAutumn ? pal.treeAccent : pal.treeLight, isNight ? 0.34 : 0.62);
    ellipse(ctx, blob.x - blob.r * 0.22, blob.y - blob.r * 0.26, blob.r * 0.56, blob.r * 0.48);
    ctx.fill();
  }
  for (const blob of blobs) {
    ctx.fillStyle = rgba(pal.cloudLight, isNight ? 0.08 : 0.14);
    ellipse(ctx, blob.x - blob.r * 0.3, blob.y - blob.r * 0.4, blob.r * 0.28, blob.r * 0.24);
    ctx.fill();
  }

  if (blossom) {
    const blossomColors = [pal.flowerPink, pal.flowerWhite, pal.flowerPink];
    for (let i = 0; i < 26; i += 1) {
      const blob = blobs[Math.floor(rng() * blobs.length)];
      const angle = rng() * Math.PI * 2;
      const d = rng() * blob.r * 0.8;
      ctx.fillStyle = blossomColors[i % blossomColors.length];
      ellipse(ctx, blob.x + Math.cos(angle) * d, blob.y + Math.sin(angle) * d * 0.8, 3.2, 2.6);
      ctx.fill();
    }
  }
  ctx.restore();
}

function drawPine(ctx, x, baseY, scale, pal, rng) {
  const snowy = pal.weather === 'snow';
  ctx.save();
  ctx.translate(x, baseY);
  ctx.scale(scale, scale);

  ctx.fillStyle = rgba(pal.ink, 0.22);
  ellipse(ctx, 0, 2, 40, 10);
  ctx.fill();

  ctx.fillStyle = mix(pal.trunk, pal.ink, 0.2);
  roundRectPath(ctx, -5, -26, 10, 28, 3);
  ctx.fill();

  const tiers = 4;
  for (let i = 0; i < tiers; i += 1) {
    const bottomY = -14 - i * 27;
    const halfW = (68 - i * 13) * (0.94 + rng() * 0.12);
    const height = 82 - i * 6;
    const topY = bottomY - height;

    ctx.beginPath();
    ctx.moveTo(0, topY);
    ctx.quadraticCurveTo(halfW * 0.5, topY + height * 0.58, halfW, bottomY);
    ctx.quadraticCurveTo(halfW * 0.35, bottomY - 8, 0, bottomY - 3);
    ctx.quadraticCurveTo(-halfW * 0.35, bottomY - 8, -halfW, bottomY);
    ctx.quadraticCurveTo(-halfW * 0.5, topY + height * 0.58, 0, topY);
    ctx.fillStyle = pal.tree;
    ctx.fill();

    ctx.beginPath();
    ctx.moveTo(-1, topY + 6);
    ctx.quadraticCurveTo(-halfW * 0.46, topY + height * 0.63, -halfW * 0.78, bottomY - 6);
    ctx.quadraticCurveTo(-halfW * 0.28, bottomY - 11, 0, bottomY - 5);
    ctx.closePath();
    ctx.fillStyle = rgba(pal.treeLight, pal.night ? 0.32 : 0.56);
    ctx.fill();

    if (snowy) {
      ctx.strokeStyle = rgba(pal.cottageTrim, 0.9);
      ctx.lineWidth = 5;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(-halfW * 0.78, bottomY - 6);
      ctx.quadraticCurveTo(-halfW * 0.35, bottomY - 12, 0, bottomY - 5);
      ctx.quadraticCurveTo(halfW * 0.35, bottomY - 12, halfW * 0.78, bottomY - 6);
      ctx.stroke();

      ctx.strokeStyle = rgba(pal.cottageTrim, 0.82);
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.moveTo(0, topY + 3);
      ctx.quadraticCurveTo(-halfW * 0.32, topY + height * 0.42, -halfW * 0.64, bottomY - 15);
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawBush(ctx, x, baseY, scale, pal, rng, dots = false) {
  ctx.save();
  ctx.translate(x, baseY);
  ctx.scale(scale, scale);
  for (let i = 0; i < 5; i += 1) {
    const bx = (i - 2) * 15 + (rng() - 0.5) * 6;
    const by = -11 - rng() * 9;
    const r = 15 + rng() * 9;
    ctx.fillStyle = i % 2 === 0 ? pal.tree : pal.treeLight;
    ellipse(ctx, bx, by, r, r * 0.8);
    ctx.fill();
  }
  if (dots) {
    for (let i = 0; i < 9; i += 1) {
      ctx.fillStyle = i % 3 === 0 ? pal.flowerWhite : pal.accent;
      ellipse(ctx, (rng() - 0.5) * 76, -12 - rng() * 24, 2.3, 2.3);
      ctx.fill();
    }
  }
  ctx.restore();
}

function drawGrass(ctx, W, pal, rng, yMin = 760, yMax = 890, count = 95, scale = 1) {
  ctx.save();
  ctx.lineCap = 'round';
  const colors = [pal.grass, pal.treeLight, mix(pal.grass, pal.groundDark, 0.5), pal.greenLight ?? shade(pal.grass, 0.18)];
  for (let i = 0; i < count; i += 1) {
    const x = rng() * W;
    const y = yMin + rng() * (yMax - yMin);
    const depth = (y - yMin) / Math.max(1, yMax - yMin);
    const bladeH = (11 + rng() * 23) * scale * (0.65 + depth * 0.7);
    const lean = (rng() - 0.5) * bladeH * 0.75;
    ctx.strokeStyle = rgba(colors[i % colors.length], 0.45 + rng() * 0.4);
    ctx.lineWidth = (1.2 + rng() * 1.5) * scale;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.quadraticCurveTo(x + lean * 0.25, y - bladeH * 0.55, x + lean, y - bladeH);
    ctx.stroke();
    if (rng() > 0.55) {
      ctx.beginPath();
      ctx.moveTo(x + 2, y);
      ctx.quadraticCurveTo(x + lean * 0.7 + 5, y - bladeH * 0.4, x + lean * 1.4 + 5, y - bladeH * 0.8);
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawFlowerHead(ctx, x, y, radius, petalColor, centerColor, petals = 6, rotation = 0) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rotation);
  ctx.fillStyle = petalColor;
  for (let i = 0; i < petals; i += 1) {
    const angle = (i / petals) * Math.PI * 2;
    ellipse(ctx, Math.cos(angle) * radius * 0.68, Math.sin(angle) * radius * 0.68, radius * 0.58, radius * 0.36, angle);
    ctx.fill();
  }
  ctx.fillStyle = centerColor;
  ellipse(ctx, 0, 0, radius * 0.34, radius * 0.34);
  ctx.fill();
  ctx.restore();
}

function drawFlowerCluster(ctx, xMin, xMax, yMin, yMax, count, pal, rng, scale = 1, palette = null) {
  const petalColors = palette ?? [pal.accent, pal.flowerPink, pal.flowerWhite, pal.accent2];
  ctx.save();
  for (let i = 0; i < count; i += 1) {
    const bx = xMin + rng() * (xMax - xMin);
    const by = yMin + rng() * (yMax - yMin);
    const depth = (by - yMin) / Math.max(1, yMax - yMin);
    const s = scale * (0.72 + depth * 0.65) * (0.8 + rng() * 0.4);
    const height = (34 + rng() * 56) * s;
    const headX = bx + (rng() - 0.5) * 30 * s;
    const headY = by - height;

    const stemColor = mix(pal.grass, pal.treeLight, 0.35);
    ctx.strokeStyle = rgba(stemColor, 0.95);
    ctx.lineWidth = 2.2 * s;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(bx, by);
    ctx.quadraticCurveTo(bx + (headX - bx) * 0.2, by - height * 0.55, headX, headY);
    ctx.stroke();

    ctx.fillStyle = rgba(pal.treeLight, 0.9);
    ellipse(ctx, bx + (headX - bx) * 0.4 - 5 * s, by - height * 0.42, 6 * s, 2.8 * s, -0.55);
    ctx.fill();
    ellipse(ctx, bx + (headX - bx) * 0.55 + 5 * s, by - height * 0.56, 5.4 * s, 2.5 * s, 0.5);
    ctx.fill();

    const petal = petalColors[Math.floor(rng() * petalColors.length)];
    const radius = (6.8 + rng() * 5.2) * s;
    const petals = rng() > 0.45 ? 6 : 5;
    drawFlowerHead(ctx, headX, headY, radius, petal, pal.accent2, petals, rng() * Math.PI);
  }
  ctx.restore();
}

function drawPuddles(ctx, pal, rng) {
  const puddles = [
    [275, 782, 92, 18],
    [520, 842, 130, 24],
    [690, 760, 70, 14],
    [160, 846, 86, 18],
  ];
  ctx.save();
  for (const [x, y, rx, ry] of puddles) {
    ctx.fillStyle = rgba(pal.water, 0.38);
    ellipse(ctx, x, y, rx, ry);
    ctx.fill();
    ctx.strokeStyle = rgba(pal.waterLight, 0.42);
    ctx.lineWidth = 2;
    ellipse(ctx, x, y, rx, ry);
    ctx.stroke();
    ctx.strokeStyle = rgba(pal.waterLight, 0.26);
    ellipse(ctx, x - rx * 0.12, y - ry * 0.15, rx * 0.55, ry * 0.45);
    ctx.stroke();
    ellipse(ctx, x + rx * 0.2, y + ry * 0.15, rx * 0.28, ry * 0.22);
    ctx.stroke();
  }
  ctx.restore();
}

function drawRain(ctx, W, pal, rng) {
  ctx.save();
  ctx.lineCap = 'round';
  for (let i = 0; i < 175; i += 1) {
    const x = rng() * (W + 120) + 30;
    const y = rng() * 920 - 40;
    const length = 18 + rng() * 42;
    ctx.strokeStyle = rgba(pal.cloudLight, 0.1 + rng() * 0.24);
    ctx.lineWidth = 0.9 + rng() * 1.5;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.lineTo(x - length * 0.22, y + length);
    ctx.stroke();
  }
  ctx.restore();
}

function drawSnowFall(ctx, W, pal, rng) {
  ctx.save();
  for (let i = 0; i < 175; i += 1) {
    const x = rng() * W;
    const y = rng() * 900;
    const radius = rng() > 0.86 ? 3.5 + rng() * 2.4 : 0.9 + rng() * 2.5;
    ctx.fillStyle = rgba('#FFFFFF', 0.38 + rng() * 0.55);
    ellipse(ctx, x, y, radius, radius);
    ctx.fill();
  }
  ctx.restore();
}

function drawFireflies(ctx, pal, rng) {
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 38; i += 1) {
    const x = 40 + rng() * 820;
    const y = 500 + rng() * 350;
    const r = 1.5 + rng() * 2.6;
    const halo = ctx.createRadialGradient(x, y, 0, x, y, r * 8);
    halo.addColorStop(0, rgba('#FFF3A6', 0.9));
    halo.addColorStop(0.32, rgba(pal.accent, 0.32));
    halo.addColorStop(1, rgba(pal.accent, 0));
    ctx.fillStyle = halo;
    ctx.fillRect(x - r * 8, y - r * 8, r * 16, r * 16);
    ctx.fillStyle = rgba('#FFFBE0', 0.95);
    ellipse(ctx, x, y, r, r);
    ctx.fill();
  }
  ctx.restore();
}

function drawFallingLeaves(ctx, W, pal, rng) {
  ctx.save();
  const colors = [pal.treeLight, pal.treeAccent, pal.accent, pal.accent2, pal.tree];
  for (let i = 0; i < 40; i += 1) {
    const x = rng() * (W + 80) - 40;
    const y = 240 + rng() * 600;
    const size = 4.5 + rng() * 6;
    const angle = rng() * Math.PI * 2;
    const color = colors[Math.floor(rng() * colors.length)];
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    ctx.fillStyle = rgba(color, 0.82);
    ctx.beginPath();
    ctx.moveTo(-size, 0);
    ctx.quadraticCurveTo(0, -size * 0.62, size, 0);
    ctx.quadraticCurveTo(0, size * 0.62, -size, 0);
    ctx.fill();
    ctx.strokeStyle = rgba(pal.ink, 0.28);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(-size * 0.8, 0);
    ctx.lineTo(size * 0.8, 0);
    ctx.stroke();
    ctx.restore();
  }
  ctx.restore();
}

function drawBirds(ctx, W, pal, rng, count = 5) {
  ctx.save();
  ctx.strokeStyle = rgba(pal.ink, pal.night ? 0.35 : 0.5);
  ctx.lineWidth = 2.1;
  ctx.lineCap = 'round';
  for (let i = 0; i < count; i += 1) {
    const x = 120 + rng() * (W - 240);
    const y = 120 + rng() * 250;
    const s = 7 + rng() * 12;
    ctx.beginPath();
    ctx.moveTo(x - s, y);
    ctx.quadraticCurveTo(x - s * 0.5, y - s * 0.72, x, y);
    ctx.quadraticCurveTo(x + s * 0.5, y - s * 0.72, x + s, y);
    ctx.stroke();
  }
  ctx.restore();
}

function drawButterflies(ctx, pal, rng) {
  ctx.save();
  for (let i = 0; i < 3; i += 1) {
    const x = 180 + rng() * 520;
    const y = 560 + rng() * 150;
    const s = 7 + rng() * 4;
    const tilt = (rng() - 0.5) * 0.7;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(tilt);
    ctx.fillStyle = rgba(pal.accent2, 0.92);
    ellipse(ctx, -s * 0.62, -s * 0.25, s * 0.72, s * 0.55, -0.45);
    ctx.fill();
    ellipse(ctx, s * 0.62, -s * 0.25, s * 0.72, s * 0.55, 0.45);
    ctx.fill();
    ctx.fillStyle = rgba(pal.accent, 0.82);
    ellipse(ctx, -s * 0.5, s * 0.32, s * 0.5, s * 0.36, -0.3);
    ctx.fill();
    ellipse(ctx, s * 0.5, s * 0.32, s * 0.5, s * 0.36, 0.3);
    ctx.fill();
    ctx.strokeStyle = rgba(pal.ink, 0.75);
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, -s * 0.5);
    ctx.lineTo(0, s * 0.55);
    ctx.stroke();
    ctx.restore();
  }
  ctx.restore();
}

function drawPumpkins(ctx, x, y, pal, rng) {
  ctx.save();
  const specs = [
    [0, 0, 22, 17],
    [-30, 6, 15, 12],
    [27, 8, 17, 13],
  ];
  for (const [dx, dy, rx, ry] of specs) {
    const px = x + dx;
    const py = y + dy;
    ctx.fillStyle = rgba(pal.ink, 0.2);
    ellipse(ctx, px, py + ry * 0.72, rx * 0.95, ry * 0.3);
    ctx.fill();
    ctx.fillStyle = pal.accent2;
    ellipse(ctx, px, py, rx, ry);
    ctx.fill();
    ctx.strokeStyle = rgba(shade(pal.accent2, -0.26), 0.65);
    ctx.lineWidth = 1.8;
    for (const k of [-0.45, 0, 0.45]) {
      ctx.beginPath();
      ctx.ellipse(px + k * rx, py, rx * 0.3, ry * 0.92, k * 0.25, -Math.PI * 0.5, Math.PI * 0.5);
      ctx.stroke();
    }
    ctx.fillStyle = pal.tree;
    ctx.fillRect(px - 2, py - ry - 7, 4, 9);
  }
  ctx.restore();
}

function drawCat(ctx, x, baseY, scale, pal) {
  ctx.save();
  ctx.translate(x, baseY);
  ctx.scale(scale, scale);
  const fur = pal.night ? '#D9A066' : '#D7894C';
  const dark = shade(fur, -0.3);
  ctx.fillStyle = rgba(pal.ink, 0.2);
  ellipse(ctx, 0, 2, 28, 6);
  ctx.fill();
  // Tail.
  ctx.strokeStyle = fur;
  ctx.lineWidth = 7;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(16, -10);
  ctx.quadraticCurveTo(40, -8, 34, -30);
  ctx.stroke();
  // Body.
  ctx.fillStyle = fur;
  ellipse(ctx, 0, -22, 19, 24);
  ctx.fill();
  // Head.
  ellipse(ctx, -2, -48, 15, 13);
  ctx.fill();
  // Ears.
  ctx.beginPath();
  ctx.moveTo(-14, -55);
  ctx.lineTo(-12, -70);
  ctx.lineTo(-3, -60);
  ctx.closePath();
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(2, -60);
  ctx.lineTo(11, -70);
  ctx.lineTo(12, -54);
  ctx.closePath();
  ctx.fill();
  // Markings.
  ctx.strokeStyle = rgba(dark, 0.6);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(-8, -56);
  ctx.lineTo(-8, -50);
  ctx.moveTo(-2, -59);
  ctx.lineTo(-2, -51);
  ctx.moveTo(4, -56);
  ctx.lineTo(4, -50);
  ctx.stroke();
  // Eyes and nose.
  ctx.fillStyle = pal.ink;
  ellipse(ctx, -7, -48, 1.7, 2);
  ctx.fill();
  ellipse(ctx, 3, -48, 1.7, 2);
  ctx.fill();
  ctx.fillStyle = pal.accent;
  ellipse(ctx, -2, -43, 2, 1.4);
  ctx.fill();
  ctx.restore();
}

function drawRainbow(ctx) {
  const colors = ['#E4776B', '#F0A65A', '#F2D56C', '#8AB77C', '#73A6C4', '#9B86B8'];
  ctx.save();
  ctx.lineCap = 'butt';
  ctx.globalAlpha = 0.3;
  colors.forEach((color, index) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 9;
    ctx.beginPath();
    ctx.arc(300, 610, 310 - index * 8.5, Math.PI * 1.08, Math.PI * 1.92);
    ctx.stroke();
  });
  ctx.restore();
}

function drawSailboat(ctx, x, y, scale, pal, rng) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale, scale);
  const bob = (rng() - 0.5) * 3;
  ctx.rotate(-0.05 + bob * 0.02);
  ctx.fillStyle = rgba(pal.ink, 0.24);
  ellipse(ctx, 0, 13, 48, 6);
  ctx.fill();
  // Hull.
  ctx.beginPath();
  ctx.moveTo(-34, 0);
  ctx.quadraticCurveTo(0, 12, 34, 0);
  ctx.lineTo(25, 12);
  ctx.quadraticCurveTo(0, 18, -25, 12);
  ctx.closePath();
  ctx.fillStyle = mix(pal.trunk, pal.cottageRoof, 0.4);
  ctx.fill();
  // Mast.
  ctx.strokeStyle = shade(pal.trunk, -0.1);
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(0, -64);
  ctx.stroke();
  // Sails.
  ctx.beginPath();
  ctx.moveTo(3, -61);
  ctx.quadraticCurveTo(34, -40, 31, -8);
  ctx.lineTo(3, -8);
  ctx.closePath();
  ctx.fillStyle = pal.cottageTrim;
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(-3, -55);
  ctx.quadraticCurveTo(-26, -34, -24, -9);
  ctx.lineTo(-3, -9);
  ctx.closePath();
  ctx.fillStyle = mix(pal.accent, pal.cottageTrim, 0.45);
  ctx.fill();
  // Pennant.
  ctx.fillStyle = pal.accent2;
  ctx.beginPath();
  ctx.moveTo(0, -64);
  ctx.lineTo(16, -59);
  ctx.lineTo(0, -54);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

function drawLandscape(ctx, W, pal, rng, extras) {
  const horizon = 600;
  drawSky(ctx, W, pal, horizon);
  if (pal.night) drawStars(ctx, W, horizon, rng, pal);

  const orbX = pal.orbLow ? 690 + rng() * 60 : 590 + rng() * 150;
  const orbY = pal.orbLow ? 470 + rng() * 20 : 150 + rng() * 70;
  drawOrb(ctx, orbX, orbY, pal.night ? 54 : 47, pal);

  if (extras.rainbow) drawRainbow(ctx);
  drawClouds(ctx, W, pal, rng, pal.weather === 'rain' ? 360 : 310);

  if (!pal.night && pal.weather !== 'rain' && pal.weather !== 'snow') {
    drawBirds(ctx, W, pal, rng, 5);
  }

  drawHills(ctx, W, pal, rng);
  drawGround(ctx, W, pal, rng);

  // The cottage sits on a little rise; the lane winds toward the viewer.
  const cottageOnLeft = rng() > 0.5;
  const cottageX = cottageOnLeft ? 268 : 636;
  const cottageBaseY = 686;
  const cottageScale = 1.02;
  const side = cottageOnLeft ? 1 : -1;

  // Background trees.
  const treeStyle = pal.treeStyle;
  if (treeStyle === 'pine') {
    drawPine(ctx, cottageX - side * 170, 654, 0.78, pal, rng);
    drawPine(ctx, cottageX - side * 220, 670, 0.96, pal, rng);
    drawPine(ctx, cottageX + side * 195, 668, 0.86, pal, rng);
  } else {
    drawRoundTree(ctx, cottageX - side * 185, 664, 0.8, pal, rng, false);
    drawRoundTree(ctx, cottageX + side * 192, 676, 0.92, pal, rng, false);
  }
  if (pal.weather === 'snow') {
    drawPine(ctx, cottageX - side * 140, 665, 0.62, pal, rng);
    drawPine(ctx, cottageX + side * 150, 660, 0.58, pal, rng);
  }

  drawPath(ctx, cottageX + side * 4, cottageBaseY + 6, cottageOnLeft ? 560 : 360, pal);
  drawCottage(ctx, cottageX, cottageBaseY, cottageScale, pal, rng, { flowers: true });

  // Bushes near the house.
  drawBush(ctx, cottageX - side * 94, cottageBaseY + 2, 0.95, pal, rng, pal.weather === 'leaves');
  drawBush(ctx, cottageX + side * 96, cottageBaseY + 4, 0.8, pal, rng, pal.weather === 'leaves');

  // Big foreground tree frames one side of the picture.
  const treeX = cottageOnLeft ? 832 : 70;
  if (treeStyle === 'pine') {
    drawPine(ctx, treeX, 868, 1.48, pal, rng);
  } else {
    drawRoundTree(ctx, treeX, 862, 1.38, pal, rng, pal.weather === 'none' || pal.weather === 'leaves');
  }

  if (pal.weather === 'rain') {
    drawPuddles(ctx, pal, rng);
    drawGrass(ctx, W, pal, rng, 742, 885, 85, 1.05);
    drawFlowerCluster(ctx, 40, 860, 782, 892, 12, pal, rng, 0.92);
  } else if (pal.weather === 'snow') {
    drawGrass(ctx, W, pal, rng, 820, 895, 30, 0.85);
    // Snow drifts.
    ctx.fillStyle = rgba(pal.cottageTrim, 0.8);
    for (let i = 0; i < 5; i += 1) {
      const dx = 60 + rng() * 780;
      const dy = 800 + rng() * 75;
      ellipse(ctx, dx, dy, 60 + rng() * 60, 12 + rng() * 8);
      ctx.fill();
    }
    drawFlowerCluster(ctx, 40, 860, 830, 890, 7, pal, rng, 0.72, [pal.accent, pal.accent, pal.flowerPink, pal.flowerWhite]);
  } else if (pal.weather === 'night') {
    drawGrass(ctx, W, pal, rng, 790, 890, 55, 0.95);
    drawFlowerCluster(ctx, 40, 860, 832, 892, 8, pal, rng, 0.78, [pal.flowerWhite, pal.flowerPink, pal.accent]);
  } else if (pal.weather === 'leaves') {
    drawPumpkins(ctx, cottageX + side * 88, cottageBaseY + 8, pal, rng);
    drawGrass(ctx, W, pal, rng, 770, 890, 70, 1);
    drawFlowerCluster(ctx, 40, 860, 805, 892, 12, pal, rng, 0.95, [pal.accent, pal.accent2, pal.flowerWhite, pal.flowerPink]);
  } else {
    drawGrass(ctx, W, pal, rng, 760, 892, 80, 1.05);
    drawFlowerCluster(ctx, 30, 870, 790, 892, 30, pal, rng, 1.05);
    drawButterflies(ctx, pal, rng);
  }

  if (pal.weather === 'rain') drawRain(ctx, W, pal, rng);
  if (pal.weather === 'snow') drawSnowFall(ctx, W, pal, rng);
  if (pal.weather === 'night') drawFireflies(ctx, pal, rng);
  if (pal.weather === 'leaves') drawFallingLeaves(ctx, W, pal, rng);
  if (extras.cat) drawCat(ctx, cottageX + side * 62, cottageBaseY + 2, 0.9, pal);
}

function drawSea(ctx, W, pal, rng, extras) {
  const horizon = 506;
  drawSky(ctx, W, pal, horizon + 20);
  if (pal.night) drawStars(ctx, W, horizon, rng, pal);

  const orbX = 430 + rng() * 120;
  const orbY = 432 + rng() * 22;
  drawOrb(ctx, orbX, orbY, 48, pal);
  if (extras.rainbow) drawRainbow(ctx);
  drawClouds(ctx, W, pal, rng, 300);
  drawBirds(ctx, W, pal, rng, 7);

  // Distant headland on the horizon.
  ctx.beginPath();
  ctx.moveTo(640, horizon + 1);
  ctx.quadraticCurveTo(720, horizon - 28, 800, horizon - 22);
  ctx.quadraticCurveTo(860, horizon - 18, 900, horizon - 34);
  ctx.lineTo(900, horizon + 4);
  ctx.closePath();
  ctx.fillStyle = rgba(pal.hillFar, 0.88);
  ctx.fill();

  // A tiny lighthouse on the headland.
  ctx.fillStyle = rgba(pal.cottageTrim, 0.9);
  ctx.beginPath();
  ctx.moveTo(784, horizon - 24);
  ctx.lineTo(790, horizon - 66);
  ctx.lineTo(803, horizon - 66);
  ctx.lineTo(809, horizon - 24);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = rgba(pal.accent, 0.88);
  ctx.fillRect(789, horizon - 50, 15, 7);
  ctx.fillStyle = rgba(pal.window, 0.95);
  ctx.fillRect(792, horizon - 76, 9, 10);
  ctx.fillStyle = rgba(pal.cottageRoof, 0.9);
  ctx.beginPath();
  ctx.moveTo(787, horizon - 76);
  ctx.lineTo(796.5, horizon - 86);
  ctx.lineTo(806, horizon - 76);
  ctx.closePath();
  ctx.fill();
  const lighthouseGlow = ctx.createRadialGradient(796, horizon - 71, 1, 796, horizon - 71, 28);
  lighthouseGlow.addColorStop(0, rgba(pal.window, 0.7));
  lighthouseGlow.addColorStop(1, rgba(pal.window, 0));
  ctx.fillStyle = lighthouseGlow;
  ctx.fillRect(766, horizon - 101, 60, 60);

  // Sea.
  const sea = ctx.createLinearGradient(0, horizon, 0, 900);
  sea.addColorStop(0, pal.seaFar);
  sea.addColorStop(0.42, pal.seaMid);
  sea.addColorStop(1, pal.seaNear);
  ctx.fillStyle = sea;
  ctx.fillRect(0, horizon, W, 900 - horizon);

  // Horizon highlight.
  ctx.strokeStyle = rgba(pal.seaShine, 0.35);
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(0, horizon);
  ctx.lineTo(W, horizon);
  ctx.stroke();

  // Glitter path from the sun.
  ctx.save();
  for (let y = horizon + 6; y < 850; y += 7) {
    const t = (y - horizon) / (850 - horizon);
    const halfW = 10 + t * 95;
    const x = orbX + Math.sin(y * 0.08) * (8 + t * 22);
    ctx.fillStyle = rgba(pal.seaShine, 0.52 * (1 - t) + 0.08);
    roundRectPath(ctx, x - halfW * (0.5 + rng() * 0.5), y, halfW * (0.8 + rng() * 1.3), 2.5 + t * 2.5, 3);
    ctx.fill();
  }
  ctx.restore();

  // Wave strokes.
  ctx.save();
  for (let i = 0; i < 62; i += 1) {
    const t = i / 62;
    const y = horizon + 8 + t * 390 + (rng() - 0.5) * 8;
    const x = -40 + rng() * (W + 40);
    const length = 26 + t * 130 * rng() + rng() * 30;
    const amp = 2 + t * 7;
    ctx.strokeStyle = i % 3 === 0 ? rgba(pal.ink, 0.18 + t * 0.12) : rgba(pal.seaShine, 0.14 + t * 0.28);
    ctx.lineWidth = 1.2 + t * 3.4;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.quadraticCurveTo(x + length * 0.5, y - amp, x + length, y + (rng() - 0.5) * 4);
    ctx.stroke();
  }
  ctx.restore();

  // Sailboat out on the water.
  drawSailboat(ctx, 590 + rng() * 70, 620 + rng() * 40, 1.05 + rng() * 0.25, pal, rng);

  // Cliff with the cottage on the left.
  ctx.beginPath();
  ctx.moveTo(0, 900);
  ctx.lineTo(0, 552);
  ctx.quadraticCurveTo(70, 538, 152, 552);
  ctx.quadraticCurveTo(220, 562, 256, 626);
  ctx.quadraticCurveTo(300, 700, 346, 900);
  ctx.closePath();
  const cliff = ctx.createLinearGradient(0, 545, 260, 880);
  cliff.addColorStop(0, pal.cliffLight);
  cliff.addColorStop(1, pal.cliff);
  ctx.fillStyle = cliff;
  ctx.fill();

  // Grass cap on the cliff.
  ctx.beginPath();
  ctx.moveTo(0, 552);
  ctx.quadraticCurveTo(70, 538, 152, 552);
  ctx.quadraticCurveTo(214, 560, 246, 610);
  ctx.quadraticCurveTo(200, 580, 152, 574);
  ctx.quadraticCurveTo(74, 562, 0, 578);
  ctx.closePath();
  ctx.fillStyle = pal.grass;
  ctx.fill();

  // Rock shadows on the cliff face.
  ctx.save();
  ctx.strokeStyle = rgba(pal.ink, 0.24);
  ctx.lineWidth = 4;
  ctx.lineCap = 'round';
  for (let i = 0; i < 9; i += 1) {
    const y = 620 + i * 27 + rng() * 10;
    const x = 25 + rng() * 140;
    ctx.beginPath();
    ctx.moveTo(x, y);
    ctx.quadraticCurveTo(x + 20, y + 8, x + 45 + rng() * 30, y + 4);
    ctx.stroke();
  }
  ctx.restore();

  // Cottage and tree on the cliff top.
  if (pal.treeStyle === 'pine') {
    drawPine(ctx, 256, 592, 0.7, pal, rng);
  } else {
    drawRoundTree(ctx, 262, 590, 0.72, pal, rng, false);
  }
  drawCottage(ctx, 112, 562, 0.7, pal, rng, { flowers: true });
  if (extras.cat) drawCat(ctx, 190, 568, 0.68, pal);

  // Foreground dune and sea thrift on the right.
  ctx.beginPath();
  ctx.moveTo(688, 900);
  ctx.quadraticCurveTo(740, 838, 810, 816);
  ctx.quadraticCurveTo(862, 800, 900, 808);
  ctx.lineTo(900, 900);
  ctx.closePath();
  ctx.fillStyle = mix(pal.path, pal.cliffLight, 0.45);
  ctx.fill();
  ctx.strokeStyle = rgba(pal.cottageTrim, 0.25);
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(700, 896);
  ctx.quadraticCurveTo(755, 840, 820, 820);
  ctx.stroke();

  ctx.fillStyle = rgba(pal.cliff, 0.82);
  ellipse(ctx, 800, 862, 40, 22);
  ctx.fill();
  ellipse(ctx, 870, 842, 32, 20);
  ctx.fill();
  ctx.fillStyle = rgba(pal.cliffLight, 0.58);
  ellipse(ctx, 792, 852, 26, 12);
  ctx.fill();
  ellipse(ctx, 863, 833, 20, 10);
  ctx.fill();

  drawGrass(ctx, W, pal, rng, 742, 828, 26, 0.85);
  drawGrass(ctx, W, pal, rng, 846, 896, 18, 0.95);
  drawFlowerCluster(ctx, 720, 880, 850, 894, 9, pal, rng, 0.9, [pal.flowerPink, pal.flowerWhite, pal.accent, pal.accent2]);
  drawFlowerCluster(ctx, 40, 230, 556, 592, 11, pal, rng, 0.52, [pal.flowerPink, pal.flowerWhite, pal.accent2]);

  if (pal.night) drawFireflies(ctx, pal, rng);
}

function addPaperTexture(ctx, size, pal, rng) {
  if (typeof document === 'undefined') return;
  const tileSize = 96;
  const tile = document.createElement('canvas');
  tile.width = tileSize;
  tile.height = tileSize;
  const tileCtx = tile.getContext('2d');
  if (tileCtx) {
    const image = tileCtx.createImageData(tileSize, tileSize);
    for (let i = 0; i < image.data.length; i += 4) {
      const value = 110 + Math.floor(rng() * 80);
      image.data[i] = value;
      image.data[i + 1] = value;
      image.data[i + 2] = value;
      image.data[i + 3] = 255;
    }
    tileCtx.putImageData(image, 0, 0);
    ctx.save();
    ctx.globalAlpha = 0.08;
    ctx.globalCompositeOperation = 'soft-light';
    ctx.drawImage(tile, 0, 0, size, size);
    ctx.restore();
  }

  const vignette = ctx.createRadialGradient(size * 0.5, size * 0.47, size * 0.26, size * 0.5, size * 0.5, size * 0.78);
  vignette.addColorStop(0, 'rgba(20, 14, 10, 0)');
  vignette.addColorStop(1, `rgba(17, 12, 9, ${pal.night ? 0.36 : 0.23})`);
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, size, size);
}

function addSignature(ctx, size, pal) {
  ctx.save();
  ctx.textAlign = 'right';
  ctx.textBaseline = 'bottom';
  ctx.font = `italic ${Math.round(size * 0.03)}px "Palatino Linotype", "Book Antiqua", Palatino, Georgia, serif`;
  ctx.fillStyle = rgba(pal.signature, 0.86);
  ctx.shadowColor = 'rgba(0, 0, 0, 0.25)';
  ctx.shadowBlur = size * 0.008;
  ctx.shadowOffsetY = 1;
  const x = size - size * 0.046;
  const y = size - size * 0.03;
  ctx.fillText('Pip', x, y);
  const width = ctx.measureText('Pip').width;
  drawHeart(ctx, x - width - size * 0.019, y - size * 0.013, size * 0.0095, rgba(pal.signature, 0.8));
  ctx.restore();
}

function detectExtras(prompt) {
  const text = String(prompt).toLowerCase();
  return {
    rainbow: /\brainbow\b|\barc\b/.test(text),
    cat: /\b(?:cat|cats|kitten|kittens|kitty)\b/.test(text),
  };
}

export function renderPainting(canvas, piece, options = {}) {
  const size = options.size ?? 900;
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const pal = paletteFor(piece);
  const rng = mulberry32(hashString(`${piece.seed}|art|${piece.paletteIndex}`));
  const extras = detectExtras(piece.prompt ?? '');

  ctx.save();
  ctx.scale(size / 900, size / 900);
  if (piece.scene === 'sea') {
    drawSea(ctx, 900, pal, rng, extras);
  } else {
    drawLandscape(ctx, 900, pal, rng, extras);
  }
  ctx.restore();

  addPaperTexture(ctx, size, pal, rng);
  addSignature(ctx, size, pal);

  if (typeof ctx.resetTransform === 'function') ctx.resetTransform();
}
