export const SCENE_NAMES = {
  rain: 'Rain',
  night: 'Night',
  garden: 'Garden',
  snow: 'Snow',
  autumn: 'Autumn',
  sea: 'Sea',
};

export const FALLBACK_SCENES = ['garden', 'autumn', 'night', 'rain', 'sea', 'snow'];

// Order matters: a rainy evening is a rain scene, a moonlit garden is a garden
// scene, and "first snow" wins over the general evening keywords.
const SCENE_PATTERNS = [
  ['rain', /\b(?:rain(?!bow)\w*|drizzl\w*|storm\w*|puddle\w*|umbrella\w*|wet|monsoon\w*|downpour\w*)\b/i],
  ['snow', /\b(?:snow\w*|winter\w*|frost\w*|ice|icy|icicle\w*|christmas\w*|holiday\w*|blizzard\w*)\b/i],
  ['sea', /\b(?:sea|seas|ocean\w*|wave\w*|beach\w*|tide\w*|shore\w*|harbou?r\w*|sail\w*|boat\w*|island\w*|coast\w*|salt\w*)\b/i],
  ['night', /\b(?:night\w*|moon\w*|star\w*|starlit|firefl\w*|dusk|dream\w*|dark|lantern\w*|twilight|midnight|evening)\b/i],
  ['garden', /\b(?:garden\w*|flower\w*|spring\w*|bloom\w*|blossom\w*|meadow\w*|tomato\w*|bee|bees|summer\w*|picnic\w*|pea|peas|seed\w*|herb\w*)\b/i],
  ['autumn', /\b(?:autumn\w*|fall|october\w*|harvest\w*|maple\w*|pumpkin\w*|cider\w*|cozy|cosy|kettle\w*|tea|bread|hearth\w*|home|fireside)\b/i],
];

export function hashString(input) {
  let hash = 0x811c9dc5;
  const text = String(input);
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193);
  }
  return hash >>> 0;
}

export function mulberry32(seed) {
  let value = seed >>> 0;
  return function random() {
    value = (value + 0x6d2b79f5) >>> 0;
    let result = value;
    result = Math.imul(result ^ (result >>> 15), result | 1);
    result ^= result + Math.imul(result ^ (result >>> 7), result | 61);
    return ((result ^ (result >>> 14)) >>> 0) / 4294967296;
  };
}

export function pick(rng, items) {
  return items[Math.floor(rng() * items.length) % items.length];
}

export function randomBetween(rng, min, max) {
  return min + (max - min) * rng();
}

export function detectScene(prompt, rng) {
  const text = String(prompt ?? '');
  for (const [scene, pattern] of SCENE_PATTERNS) {
    if (pattern.test(text)) return scene;
  }
  return pick(rng, FALLBACK_SCENES);
}
