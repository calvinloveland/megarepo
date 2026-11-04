# slop

[slop](https://github.com/calvinloveland/megarepo/tree/main/active/dev-tools/slop) is a meta-language where descriptions are the source and code is a derivation.

Every `n` lines of code must be followed by a comment describing them. Every `n` of those comments must be followed by a super-comment describing them, recursively, up to a single root description of the file. The comment tree is the program; the code is an implementation detail attached to its leaves.

Two properties are enforced mechanically:

- **Each description is self-sufficient.** `slop strip` deletes the code and leaves only the description tree; `slop rebuild` regenerates the exact bytes from that tree. Level-1 code is produced from its description without reading any code; a super-description is produced from its children's descriptions without reading anything below them.
- **Equal descriptions mean equal derivations.** A content-addressed store keys every description to its derivation, so two sections that share a description must share their code. A disagreement is a reported collision, never an overwrite.

Quick start (Python is not on `PATH` on this NixOS host):

```bash
nix-shell -p python3 --run "bash examples/demo.sh"
nix-shell -p python3 --run "PYTHONPATH=src python3 -m slop check examples --strict"
```

Full documentation: [docs/index.md](docs/index.md).
