# AGENTS.md — slop

Project-local guidance for `active/dev-tools/slop`. Read the root `AGENTS.md` first; this file only adds what is specific to slop.

## What this project is

A prototype of a description-first meta-language. The description tree is the parsed, validated source of truth; code is a derivation keyed by description. Start with `docs/index.md`.

## Non-negotiable invariants

These are the properties the tests exist to protect. Do not weaken them for convenience.

1. **Canonical rendering is a pure function of the tree.** `Document.render()` must depend only on the parsed tree, `lang`, `n`, and `form` — never on the input bytes. Equal trees render equal bytes.
2. **Description identity is content-based.** `desc_key` includes language and level. Never key a store entry on file path, line number, or position.
3. **The store never overwrites.** Same key with a different derivation is a `CollisionError` with both sides reported. Do not add a `--force` that silently rewrites an entry.
4. **`check` does not mutate.** It reports drift against the store; `seal` is the only writer.
5. **`rebuild` reads descriptions and the store only.** It must not consult the original code, sibling code, or the filesystem beyond the skeleton and the store. Otherwise the regeneration experiment proves nothing.
6. **Structure errors are hard errors.** Undescribed code, oversized blocks, misplaced levels, and multiple roots raise `SlopError` with `path:line`; do not downgrade them to warnings.

## Workflow

Python is not on `PATH` on this host. Use:

```bash
nix-shell -p python3Packages.pytest --run "python -m pytest"
nix-shell -p python3 --run "PYTHONPATH=src python3 -m slop check examples --strict"
nix-shell -p python3 --run "bash examples/demo.sh"
```

`examples/tally.py` and `examples/shared_*.py` must stay canonical (`slop fmt` clean) and the demo must keep passing end to end.

## When changing the format

- A new marker, directive field, or canonical-layout rule needs: a parser test, a rejection test for the malformed version, a render/idempotence test, and a line in `docs/index.md`.
- Extending `form=` or adding a command must keep old documents parseable; the store is a cache, but the file format is not.
- If a change alters canonical bytes, run `slop fmt examples/` and re-run the round-trip tests.

## Style

- Small modules, small functions, one concept per function (`desc_key`, `canonical_block`, `derivation`).
- Errors should tell the user the exact `path:line` and what to do next.
- Comments explain why a rule exists; the syntax docs explain what the rule is.
- No network calls, no model calls, no dependencies beyond the standard library. `slop rebuild --fill` is a documented future idea, not an implemented one.
