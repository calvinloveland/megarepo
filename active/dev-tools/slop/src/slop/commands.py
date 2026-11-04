"""Command implementations shared by the slop CLI."""

from __future__ import annotations

import difflib
from collections import Counter
from pathlib import Path

from slop.model import (
    DIRECTIVE_RE,
    FORM_CODE,
    FORM_SKELETON,
    Document,
    SlopError,
    parse,
)
from slop.store import CollisionError, DerivationStore

DEFAULT_STORE = Path(".slop/store")


def display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(path)


def find_documents(paths: list[str]) -> list[Path]:
    """Expand files and directories into slop documents."""
    found: list[Path] = []
    for raw in paths or ["."]:
        path = Path(raw)
        if path.is_dir():
            candidates = sorted(p for p in path.rglob("*") if p.is_file())
            for candidate in candidates:
                if not _excluded(candidate) and _looks_like_slop(candidate):
                    found.append(candidate)
        elif path.is_file():
            if not _looks_like_slop(path):
                raise SlopError(f"{raw}: not a slop document (no slop directive)")
            found.append(path)
        else:
            raise SlopError(f"{raw}: no such file or directory")
    return found


def _excluded(path: Path) -> bool:
    return any(part in {".git", ".slop", "node_modules", ".venv"} for part in path.parts)


def _looks_like_slop(path: Path) -> bool:
    if path.suffix == ".slop":
        return True
    try:
        with path.open("r", encoding="utf-8") as handle:
            for _ in range(3):
                line = handle.readline()
                if not line:
                    return False
                if not line.strip():
                    continue
                return bool(DIRECTIVE_RE.match(line))
    except (UnicodeDecodeError, OSError):
        return False
    return False


def load_documents(paths: list[str]) -> list[Document]:
    documents = [parse(path.read_text(encoding="utf-8"), path) for path in find_documents(paths)]
    if not documents:
        raise SlopError("no slop documents found in " + ", ".join(paths or ["."]))
    return documents


def _source(document: Document, node) -> str:
    where = display(document.path) if document.path else "<text>"
    return f"{where}:{node.lineno}"


def check(paths: list[str], store_path: str, strict: bool) -> int:
    documents = load_documents(paths)
    store = DerivationStore(store_path)
    errors: list[str] = []
    warnings: list[str] = []
    nodes = 0

    for document in documents:
        nodes += len(document.nodes())
        canonical = document.render()
        actual = document.path.read_text(encoding="utf-8") if document.path else canonical
        if canonical != actual:
            warnings.append(f"{display(document.path)}: not in canonical form (run 'slop fmt')")
        for node in document.nodes():
            entry = store.get(document.lang, node.level, node.desc)
            where = _source(document, node)
            if entry is None:
                warnings.append(
                    f"{where}: unsealed level-{node.level} description "
                    f"{_preview(node.desc)} (run 'slop seal')"
                )
            elif entry["derivation"] != node.derivation():
                errors.append(
                    f"{where}: stored derivation for {_preview(node.desc)} disagrees\n"
                    + _diff(entry["derivation"], node.derivation())
                )

    for message in errors:
        print(f"ERROR {message}")
    for message in warnings:
        print(f"{'ERROR' if strict else 'WARN '} {message}")
    print(
        f"\n{len(documents)} document(s), {nodes} description(s), "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
    )
    if strict and warnings and not errors:
        print("strict: warnings counted as errors")
    return 1 if errors or (strict and warnings) else 0


def seal(paths: list[str], store_path: str) -> int:
    documents = load_documents(paths)
    store = DerivationStore(store_path)
    counts: Counter[str] = Counter()
    failures = 0

    for document in documents:
        ordered = sorted(document.nodes(), key=lambda node: node.level)
        for node in ordered:
            try:
                status = store.put(
                    document.lang,
                    node.level,
                    node.desc,
                    node.derivation(),
                    _source(document, node),
                )
            except CollisionError as error:
                failures += 1
                print(f"ERROR {error}\n{_diff(error.existing, error.incoming)}")
                continue
            counts[status] += 1
            if status == "reused":
                print(f"reuse {_source(document, node)}: {_preview(node.desc)}")

    print(
        f"\nsealed {sum(counts.values())} description(s): "
        f"{counts['created']} created, {counts['reused']} reused, {failures} collision(s)"
    )
    return 1 if failures else 0


def fmt(paths: list[str], check_only: bool) -> int:
    changed = 0
    for path in find_documents(paths):
        document = parse(path.read_text(encoding="utf-8"), path)
        canonical = document.render()
        if canonical == path.read_text(encoding="utf-8"):
            continue
        changed += 1
        if check_only:
            print(f"would reformat {display(path)}")
        else:
            path.write_text(canonical, encoding="utf-8")
            print(f"reformatted {display(path)}")
    print(f"{changed} document(s) {'need formatting' if check_only else 'reformatted'}")
    return 1 if check_only and changed else 0


def strip(paths: list[str], store_path: str) -> int:
    documents = load_documents(paths)
    written = 0
    for document in documents:
        skeleton = Document(
            lang=document.lang,
            n=document.n,
            root=document.root,
            form=FORM_SKELETON,
            prefix=document.prefix,
            path=document.path,
        )
        target = _output_path(document.path, store_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(skeleton.render(), encoding="utf-8")
        print(f"stripped {display(document.path)} -> {display(target)}")
        written += 1
    print(f"\n{written} skeleton(s) written; code can be regenerated with 'slop rebuild'")
    return 0


def rebuild(paths: list[str], store_path: str) -> int:
    """Regenerate code from descriptions alone: no code, no sibling context."""
    documents = load_documents(paths)
    store = DerivationStore(store_path)
    missing: list[str] = []
    mismatched: list[str] = []

    for document in documents:
        if document.form != FORM_SKELETON:
            raise SlopError(
                f"{display(document.path)}: rebuild needs a skeleton document; "
                f"run 'slop strip' first"
            )
        for node in sorted(document.nodes(), key=lambda item: -item.level):
            entry = store.get(document.lang, node.level, node.desc)
            where = _source(document, node)
            if entry is None:
                missing.append(f"{where}: {_preview(node.desc)}")
                continue
            if node.level == 1:
                node.code = _reindent(entry["derivation"], node.desc_lead)
            elif entry["derivation"] != node.derivation():
                mismatched.append(
                    f"{where}: stored children for {_preview(node.desc)} disagree\n"
                    + _diff(entry["derivation"], node.derivation())
                )
        document.form = FORM_CODE

    if missing or mismatched:
        for message in mismatched:
            print(f"ERROR {message}")
        for message in missing:
            print(f"MISSING {message}")
        print(
            f"\n{len(missing)} description(s) have no derivation yet. "
            "Write the section, then run 'slop seal' where the code lives."
        )
        return 1

    for document in documents:
        rendered = document.render()
        parse(rendered, document.path)  # the regenerated file must still be a legal slop document
        target = _code_path(document.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered, encoding="utf-8")
        print(f"rebuilt {display(target)} from descriptions ({document.digest[:12]})")
    return 0


def tree(paths: list[str], store_path: str) -> int:
    store = DerivationStore(store_path)
    for document in load_documents(paths):
        print(document.describe(display(document.path)))
        _print_node(document, document.root, store, depth=0)
    return 0


def _print_node(document: Document, node, store: DerivationStore, depth: int) -> None:
    entry = store.get(document.lang, node.level, node.desc)
    state = "sealed" if entry else "unsealed"
    indent = "  " * depth
    print(
        f"{indent}L{node.level} {node.digest(document.lang)[:8]} {state:8s} "
        f"{_preview(node.desc)}  ({_source(document, node)})"
    )
    for child in node.children:
        _print_node(document, child, store, depth + 1)


def _reindent(derivation: str, lead: str) -> list[str]:
    lines = derivation.split("\n") if derivation else []
    return [f"{lead}{line}" if line.strip() else "" for line in lines]


def _output_path(source: Path | None, store_path: str) -> Path:
    base = Path(store_path).parent / "skeletons"
    if source is None:
        return base / "stdin.slop"
    return base / f"{source.name}.slop"


def _code_path(skeleton: Path | None) -> Path:
    if skeleton is None:
        return Path("rebuilt")
    name = skeleton.name
    return skeleton.with_name(name[: -len(".slop")] if name.endswith(".slop") else name + ".out")


def _preview(text: str, width: int = 58) -> str:
    single = " ".join(text.split())
    return single if len(single) <= width else single[: width - 1] + "…"


def _diff(existing: str, incoming: str) -> str:
    return "\n".join(
        difflib.unified_diff(
            existing.splitlines(),
            incoming.splitlines(),
            fromfile="already sealed",
            tofile="this section",
            lineterm="",
        )
    )
