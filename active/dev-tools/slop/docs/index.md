# slop

`slop` is a meta-language that sits on top of any other language. Descriptions are the source of truth; code is a derivation of a description.

## The shape of a slop document

A file is a tree of descriptions:

- Every block of up to `n` code lines is followed by a **level-1 description**.
- Every block of up to `n` level-1 descriptions is followed by a **level-2 description** (a super-comment).
- This repeats until a single root description covers the whole file.

Blocks are greedy: a short block may only be the trailing block at its level, so the tree shape of a given file is unique. Descriptions align with the first line of what they describe.

```
# slop: lang=python n=4
import json
from pathlib import Path

def load(path):
    return json.loads(Path(path).read_text())
#: read a json document from disk

def ranked(document):
    return sorted(document.items(), key=lambda pair: pair[1], reverse=True)
#: sort a mapping by value, highest first
#:: load a json mapping and rank it by value
```

The number of colons is the level: `#:` describes code, `#::` describes `#:` descriptions, `#:::` describes `#::` descriptions, and so on. A `|` after the colons continues the previous description at that level:

```
#: read whitespace separated words,
#:| keeping duplicates.
```

Any of `#`, `//`, `--`, or `;` works as the comment prefix; the directive picks the language and `n`.

## Why the descriptions are the language

The tree has two properties that ordinary comments do not have.

**1. Each description is independently expandable.** Nothing in a level-1 description refers to the code it covers, and nothing in a level-2 description refers to the code below its children. So a description can be handed to a reader (a person or a model) with no surrounding file. If the reader cannot reproduce the exact code from the description alone, the description is incomplete. That is the whole enforcement mechanism for "correct descriptions".

**2. Equal descriptions have equal derivations.** A description hashes to a key, and the key maps to exactly one derivation:

| Level | Description | Derivation |
| --- | --- | --- |
| 1 | prose about code | the code block |
| ≥ 2 | prose about descriptions | the child description texts |

Two sections that use the same description anywhere in the repository, in any file, must therefore produce identical code. Sealing a section that disagrees with an already-stored one is a collision, not an update. This is the same trick as a Nix derivation or a Merkle tree: identity comes from content, not from position.

Notice what this does to naming. `def clamp(...)` and `def bounded(...)` with identical bodies cannot share the description "keep value inside the inclusive low..high range", because their code differs. Either the description names the function, or the two sections are genuinely different and deserve different descriptions. The store makes that cost visible at seal time instead of at review time.

## The store

`slop seal` walks a document bottom-up and records every `description -> derivation` pair under `.slop/store/` (one small JSON file per description, sharded by hash). Entries keep the `file:line` of every section that uses them, so a collision names both sides.

- Keys include language and level: the same prose means different things over Python and over a super-comment.
- `slop check` compares each section against the store and refuses to write anything; drift is reported, never auto-fixed.
- The store is a build artifact derived from the code, so `.slop/` is gitignored.

## Commands

| Command | What it does |
| --- | --- |
| `slop check [paths]` | Validate structure, canonical form, and agreement with the store. `--strict` turns warnings into errors. |
| `slop seal [paths]` | Record every description's derivation, reporting collisions. |
| `slop fmt [paths]` | Rewrite documents in canonical form (`--check` to report only). |
| `slop strip [paths]` | Write description-only skeletons to `.slop/skeletons/`. |
| `slop rebuild [skeleton]` | Regenerate code from descriptions plus the store; fails loudly on any description with no derivation. |
| `slop tree [paths]` | Print the description tree with digests, levels, and seal state. |

A typical loop:

```bash
slop seal src/            # descriptions and code agree, derivations recorded
slop strip src/app.py     # throw the code away
slop rebuild .slop/skeletons/app.py.slop
diff src/app.py .slop/skeletons/app.py   # byte identical
slop check src/ --strict  # nothing unsealed, everything canonical
```

Everything is canonical: `fmt` output is a pure function of the tree. Sections are separated by exactly one blank line, descriptions sit at the indentation of what they describe, and re-rendering a rendered document is a no-op. Equal trees therefore render equal bytes.

## What is actually enforced, and what is not

| Claim | Mechanically enforced? | How |
| --- | --- | --- |
| Every code block is described | yes | parser rejects undescribed code, oversized blocks, and misplaced levels |
| Every description tree has one root | yes | parser requires exactly one root and no orphaned level |
| Descriptions are sufficient to reproduce the code | yes, for sealed sections | `strip` + `rebuild` round-trips byte for byte; missing derivations fail the build |
| Equal descriptions have equal code | yes | content-addressed store, collision on disagreement |
| A description is *true* | no | only an independent regeneration can test that |

The last row is the honest limit. A description can be self-consistent, sealed, and still describe the wrong thing; the store cannot read prose. The intended protocol is an adversarial one: give a fresh reader nothing but the description, have it write the section, then diff. A diff is evidence that the description was under-specified. The repair is always the same — move the missing information *up* into the description, never down into the code, because the description is the thing being maintained.

## Relationship to other ideas

- **Literate programming** inverts the ratio of prose to code but keeps the program as the artifact and prose as explanation. Here the prose tree is the artifact and the code is a cache.
- **Docstring tests** check that examples still run. `slop rebuild` is the stronger version: the whole section must be reproducible, not just an example of it.
- **Content-addressed builds** (Nix) key outputs to inputs. slop keys code to its description and descriptions to their children, so the whole file is a hash tree whose leaves are prose.
- **Semantic deduplication**: the constraint "same description, same code" is what makes copy-paste refactoring measurable. Duplicated descriptions are duplicated code by construction, and differing code under one description is a signal that the description is too vague.

## Design questions this prototype exposes

- **Granularity.** `n` is a per-file knob. Small `n` makes the tree deep and the descriptions tiny; large `n` makes each description carry more. There is no automatic choice yet.
- **Under-specified descriptions are invisible until regeneration.** The tool proves sufficiency only for descriptions that were sealed from existing code, which is circular. A future `slop rebuild --fill` would call a model to produce a first attempt, making the experiment routine rather than manual.
- **Near-duplicate descriptions.** Identity is exact string equality, normalized only for trailing whitespace. "add one to x" and "increment x" are different keys that do the same thing. A similarity pass could flag these, but merging them is a judgement call that belongs to a human.
- **Context outside the section.** Imports, free variables, and enclosing declarations are not derivable from a level-1 description unless the description states them or the block includes them. This prototype keeps blocks self-contained by convention and does not analyse the target language.
- **The store is local.** The "same description, same code" property is global only if the store is shared. A repository-wide store is the natural next step; a network-wide one is the interesting one.

## Layout

```
src/slop/model.py     parser, validation, canonical rendering, digests
src/slop/store.py     content-addressed description -> derivation store
src/slop/commands.py  check, seal, fmt, strip, rebuild, tree
src/slop/cli.py       argparse entry point
tests/                structure, store identity, and round-trip tests
examples/             a three-level document, a shared description, a demo script
```

Run the tests and the demo:

```bash
nix-shell -p python3Packages.pytest --run "python -m pytest"
nix-shell -p python3 --run "bash examples/demo.sh"
```
