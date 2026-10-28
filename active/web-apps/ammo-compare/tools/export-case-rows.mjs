/**
 * Serialize the enriched load rows for the case-weight generator.
 *
 * The browser keeps this enrichment in app.js; the Python generator needs the
 * same numbers (energy, effective range, recoil, jurisdiction restrictions)
 * without re-implementing the ballistic model or the legal overlay. Run from the
 * project root:
 *
 *   node tools/export-case-rows.mjs > /tmp/ammo-case-rows.json
 *
 * The output is `{ jurisdictions, rows }` so the generator can build one
 * comparison set per jurisdiction from the same rules the table filters on.
 *
 *   node tools/export-case-rows.mjs --products
 *
 * `--products` exports the product catalog instead: one row per box, carrying the
 * cartridge's geometry and the box's own bullet weight, velocity, and price. The
 * generator solves a case per listing and per cartridge's listings from these.
 */
import { AMMO } from '../data/ammo.js';
import { derive } from '../lib/ballistics.js';
import { effectiveRangeYd } from '../lib/trajectory.js';
import { recoilProfile } from '../lib/recoil.js';
import { JURISDICTIONS, restrictionsFor } from '../lib/legality.js';
import { PRODUCTS, productRow } from '../lib/products.js';

const productMode = process.argv.includes('--products');

const rows = AMMO.map((load) => {
  const derived = derive(load);
  return {
    id: load.id,
    name: load.name,
    category: load.category,
    introduced: load.introduced ?? null,
    bulletGr: load.bulletGr,
    velocityFps: load.velocityFps,
    energyFtLb: derived.energyFtLb,
    effectiveRangeYd: effectiveRangeYd(load),
    recoilFtLb: recoilProfile(load).recoilFtLb,
    costPerRound: load.costPerRound ?? null,
    caseLengthMm: load.caseLengthMm ?? null,
    // Which jurisdictions restrict this load, so the generator can scope a case
    // to "loads a civilian may own in X" without duplicating the rules.
    restrictedIn: restrictionsFor(load).map((restriction) => restriction.code),
  };
});

const jurisdictions = JURISDICTIONS.map(({ code, label, scope }) => ({ code, label, scope }));

if (productMode) {
  const products = PRODUCTS.map((product) => {
    const row = productRow(product);
    if (!row) return null;
    return {
      id: product.id,
      name: `${product.brand} ${product.line}`,
      cartridgeId: row.cartridgeId,
      cartridgeName: row.cartridgeName,
      category: row.category,
      introduced: row.introduced ?? null,
      bulletGr: row.bulletGr,
      velocityFps: row.velocityFps,
      energyFtLb: row.energyFtLb,
      effectiveRangeYd: row.effectiveRangeYd,
      recoilFtLb: row.recoilFtLb,
      costPerRound: row.pricePerRound,
      caseLengthMm: row.caseLengthMm ?? null,
      restrictedIn: row.restrictions.map((restriction) => restriction.code),
    };
  }).filter(Boolean);
  process.stdout.write(
    JSON.stringify({ jurisdictions, cartridges: [...new Set(products.map((p) => p.cartridgeId))], rows: products }, null, 1),
  );
} else {
  process.stdout.write(JSON.stringify({ jurisdictions, rows }, null, 1));
}
