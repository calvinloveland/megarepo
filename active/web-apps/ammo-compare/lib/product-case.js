/**
 * Case weights for the product catalog.
 *
 * Same solver, same criteria, different dataset: `tools/build-cases.py --products`
 * emits one case per box (`all` listings) and one per cartridge's boxes
 * (`9mm`, `45-70`, …). The cartridge payload in `data/cases.js` is untouched, so
 * the two can be regenerated independently.
 *
 * The rank maths lives in `lib/case.js`; this module only reads the payload.
 */
import {
  PRODUCT_CASES,
  PRODUCT_CASE_CRITERIA,
  PRODUCT_CASE_SCOPES,
} from '../data/product-cases.js';
import { CASE_CRITERIA, criteriaForScope, rankCase } from './case.js';

export { PRODUCT_CASES, PRODUCT_CASE_CRITERIA, PRODUCT_CASE_SCOPES };

/**
 * The product payload is generated from the same CRITERIA list as the cartridge
 * payload. If that ever drifts, every stored weight would mean something else —
 * so the app reads the product copy for product cases and the tests assert the
 * two agree.
 */
export function productCriteriaFor(scope) {
  return PRODUCT_CASE_CRITERIA.filter(
    (criterion) => !criterion.scopes || criterion.scopes.includes(scope),
  );
}

export function productResult(id, scope) {
  const entry = PRODUCT_CASES[id];
  if (!entry) return null;
  const result = entry.scopes[scope];
  if (!result) return null;
  return { ...result, scope, id };
}

export function autoProductCase(id) {
  const entry = PRODUCT_CASES[id];
  if (!entry) return null;
  return productResult(id, entry.auto);
}

export function productScopeOptions(id) {
  const entry = PRODUCT_CASES[id];
  if (!entry) return [];
  return Object.keys(entry.scopes).map((scope) => ({
    scope,
    label: PRODUCT_CASE_SCOPES[scope]?.label ?? scope,
    count: PRODUCT_CASE_SCOPES[scope]?.count ?? 0,
  }));
}

/** Ranking over product rows; the maths is shared with the cartridge cases. */
export function rankProductCase(rows, scope, weights, selectedId, percentiles = null) {
  return rankCase(rows, scope, weights, selectedId, percentiles);
}

/** Guard for the tests and the app: the two criteria payloads must agree. */
export function criteriaPayloadsAgree() {
  return JSON.stringify(PRODUCT_CASE_CRITERIA) === JSON.stringify(CASE_CRITERIA);
}

export { criteriaForScope };
