import { detectScene, hashString, mulberry32, pick } from './core.js';
import { POEMS, generatePoem } from './poems.js';
import { paletteCount } from './art.js';

export const DEFAULT_PROMPT = 'a quiet evening with rain on the roof';
export const PROMPT_IDEAS = [
  'rain on the roof',
  'fireflies over the meadow',
  'first snow at the cottage',
  'tomato garden in July',
  'golden October afternoon',
  'low tide at the blue bay',
];
export const MAX_PROMPT_LENGTH = 140;

export function cleanPrompt(value) {
  const text = String(value ?? '')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, MAX_PROMPT_LENGTH);
  return text || DEFAULT_PROMPT;
}

export function composePiece(promptInput, nonce = 0, options = {}) {
  const prompt = cleanPrompt(promptInput);
  const seed = hashString(`${prompt.toLowerCase()}|${nonce}`);
  const rng = mulberry32(seed);
  const scene = detectScene(prompt, rng);
  const title = pick(rng, POEMS[scene].titles);
  const poem = generatePoem(scene, rng);
  const paletteIndex = Math.floor(rng() * paletteCount(scene));
  const id = options.id ?? `piece-${seed.toString(36)}-${paletteIndex}`;

  return {
    id,
    prompt,
    seed,
    scene,
    paletteIndex,
    title,
    poem,
    createdAt: options.createdAt ?? null,
  };
}
