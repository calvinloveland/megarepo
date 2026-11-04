"""The slop data model: parse, validate, and canonically render description trees.

A slop document is a comment tree over code. Level-1 descriptions cover up to
``n`` code lines, level-2 descriptions cover up to ``n`` level-1 descriptions,
and so on until one root description covers the whole file.

The tree is the source of truth. Code is a derivation of a level-1
description, and a description is a derivation of the level above it.
"""

from __future__ import annotations

import json
import re
import textwrap
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

COMMENT_PREFIXES = ("//", "#", "--", ";")

DIRECTIVE_RE = re.compile(
    r"^(?P<lead>[ \t]*)(?P<prefix>//|#|--|;)\s*slop:\s*(?P<rest>.*?)\s*$"
)
DESC_RE = re.compile(
    r"^(?P<lead>[ \t]*)(?P<prefix>//|#|--|;)"
    r"(?P<colon>:+)(?P<cont>\|)?(?:[ \t]+(?P<text>.*?))?[ \t]*$"
)

FORM_CODE = "code"
FORM_SKELETON = "skeleton"


class SlopError(Exception):
    """A slop document or store is not well formed."""


def canonical_block(lines: list[str]) -> str:
    """Normalize a block of code so equal blocks compare equal across indentation."""
    text = textwrap.dedent("\n".join(lines))
    normalized = [line.rstrip() for line in text.split("\n")]
    while normalized and not normalized[0]:
        normalized.pop(0)
    while normalized and not normalized[-1]:
        normalized.pop()
    return "\n".join(normalized)


def desc_key(lang: str, level: int, desc: str) -> str:
    """Stable identity of a description, independent of its position or code."""
    payload = json.dumps(
        {"lang": lang, "level": level, "desc": desc},
        sort_keys=True,
        separators=(",", ":"),
    )
    return sha256(payload.encode()).hexdigest()


@dataclass
class Node:
    level: int
    desc_lines: list[str]
    code: list[str] = field(default_factory=list)
    children: list["Node"] = field(default_factory=list)
    lineno: int = 0
    desc_lead: str = ""

    @property
    def desc(self) -> str:
        return "\n".join(self.desc_lines)

    @property
    def code_lead(self) -> str:
        for line in self.code:
            if line.strip():
                return line[: len(line) - len(line.lstrip())]
        return self.desc_lead

    @property
    def canonical_lead(self) -> str:
        """Indentation this node's description should use in canonical form."""
        if self.level == 1:
            return self.code_lead if self.code else self.desc_lead
        return self.children[0].canonical_lead

    def derivation(self) -> str:
        """What this description expands to at its own level."""
        if self.level == 1:
            return canonical_block(self.code)
        return json.dumps([child.desc for child in self.children], ensure_ascii=False)

    def walk(self) -> list["Node"]:
        nodes = [self]
        for child in self.children:
            nodes.extend(child.walk())
        return nodes

    def digest(self, lang: str) -> str:
        child_digest = "".join(child.digest(lang) for child in self.children)
        payload = f"{desc_key(lang, self.level, self.desc)}|{child_digest}"
        return sha256(payload.encode()).hexdigest()


@dataclass
class Document:
    lang: str
    n: int
    root: Node
    form: str = FORM_CODE
    prefix: str = "#"
    path: Path | None = None

    def nodes(self) -> list[Node]:
        return self.root.walk()

    @property
    def digest(self) -> str:
        return self.root.digest(self.lang)

    def render(self) -> str:
        header = f"{self.prefix} slop: lang={self.lang} n={self.n}"
        if self.form == FORM_SKELETON:
            header += " form=skeleton"
        lines = [header]
        render_lines(self.root, self.prefix, self.form, lines)
        return "\n".join(lines) + "\n"

    def describe(self, where: str = "<text>") -> str:
        return f"{where}: {self.lang} n={self.n} root={self.digest[:12]}"


def render_lines(node: Node, prefix: str, form: str, out: list[str]) -> None:
    """Append a node's canonical lines to ``out``.

    Every level-1 section is separated by one blank line. The separator is a
    function of the tree, not of the input, so equal trees render equal bytes.
    """
    if node.level == 1:
        if len(out) > 1:
            out.append("")
        if form == FORM_CODE:
            out.extend(node.code)
        lead = node.canonical_lead
    else:
        for child in node.children:
            render_lines(child, prefix, form, out)
        lead = node.canonical_lead
    marks = ":" * node.level
    first = node.desc_lines[0] if node.desc_lines else ""
    out.append(f"{lead}{prefix}{marks} {first}" if first else f"{lead}{prefix}{marks}")
    for extra in node.desc_lines[1:]:
        out.append(f"{lead}{prefix}{marks}| {extra}" if extra else f"{lead}{prefix}{marks}|")


def _parse_directive(match: re.Match[str], where: str, lineno: int) -> tuple[str, int, str]:
    rest = match["rest"]
    fields: dict[str, str] = {}
    for token in rest.split():
        if "=" not in token:
            raise SlopError(f"{where}:{lineno}: directive field {token!r} must be key=value")
        key, _, value = token.partition("=")
        if key in fields:
            raise SlopError(f"{where}:{lineno}: duplicate directive field {key!r}")
        fields[key] = value
    unknown = set(fields) - {"lang", "n", "form"}
    if unknown:
        raise SlopError(f"{where}:{lineno}: unknown directive field(s): {', '.join(sorted(unknown))}")
    try:
        lang = fields["lang"]
    except KeyError:
        raise SlopError(f"{where}:{lineno}: directive is missing lang=...") from None
    if not lang:
        raise SlopError(f"{where}:{lineno}: lang must not be empty")
    try:
        n = int(fields.get("n", "3"))
    except ValueError:
        raise SlopError(f"{where}:{lineno}: n must be an integer") from None
    if n < 1:
        raise SlopError(f"{where}:{lineno}: n must be at least 1")
    form = fields.get("form", FORM_CODE)
    if form not in (FORM_CODE, FORM_SKELETON):
        raise SlopError(f"{where}:{lineno}: form must be {FORM_CODE!r} or {FORM_SKELETON!r}")
    return lang, n, form


def _check_block_size(
    where: str,
    lineno: int,
    level: int,
    count: int,
    n: int,
    previous_size: int | None,
) -> None:
    if count > n:
        raise SlopError(
            f"{where}:{lineno}: level-{level} description covers {count} children but n={n}"
        )
    if previous_size is not None and previous_size < n:
        raise SlopError(
            f"{where}:{lineno}: level-{level} block follows a short block "
            f"({previous_size} < n={n}); only a trailing block may be short"
        )


def parse(text: str, path: str | Path | None = None) -> Document:
    """Parse a slop document, raising SlopError on any structural violation."""
    where = str(path) if path else "<text>"
    raw_lines = text.splitlines()

    header: tuple[str, int, str, str] | None = None
    start = 0
    for index, line in enumerate(raw_lines):
        if not line.strip():
            continue
        match = DIRECTIVE_RE.match(line)
        if not match:
            raise SlopError(
                f"{where}:{index + 1}: first non-blank line must be a slop directive, "
                f"e.g. '{COMMENT_PREFIXES[1]} slop: lang=python n=3'"
            )
        lang, n, form = _parse_directive(match, where, index + 1)
        header = (lang, n, form, match["prefix"])
        start = index + 1
        break
    if header is None:
        raise SlopError(f"{where}: document is empty")
    lang, n, form, prefix = header

    pending: dict[int, list[Node]] = {}
    previous_size: dict[int, int] = {}
    last_node: Node | None = None
    open_code: list[str] = []
    open_code_line = 0

    for index, line in enumerate(raw_lines[start:]):
        lineno = start + index + 1
        desc_match = DESC_RE.match(line)
        if desc_match is None:
            if not line.strip() and not open_code:
                continue
            if form == FORM_SKELETON:
                raise SlopError(f"{where}:{lineno}: skeleton documents must not contain code")
            if not open_code:
                open_code_line = lineno
            open_code.append(line)
            continue

        level = len(desc_match["colon"])
        text_line = desc_match["text"] or ""
        lead = desc_match["lead"]

        if desc_match["cont"]:
            if last_node is None or last_node.level != level:
                raise SlopError(
                    f"{where}:{lineno}: continuation '|' does not follow a level-{level} description"
                )
            last_node.desc_lines.append(text_line)
            continue

        if level == 1:
            if form == FORM_SKELETON:
                if open_code:
                    raise SlopError(f"{where}:{lineno}: skeleton documents must not contain code")
                node = Node(level=1, desc_lines=[text_line], lineno=lineno, desc_lead=lead)
                size = 0
            else:
                if not open_code:
                    raise SlopError(
                        f"{where}:{lineno}: level-1 description has no code lines to describe"
                    )
                size = sum(1 for code_line in open_code if code_line.strip())
                node = Node(
                    level=1,
                    desc_lines=[text_line],
                    code=open_code,
                    lineno=lineno,
                    desc_lead=lead,
                )
                open_code = []
        else:
            if open_code:
                raise SlopError(
                    f"{where}:{lineno}: level-{level} description while code from line "
                    f"{open_code_line} is still undescribed"
                )
            children = pending.get(level - 1, [])
            if not children:
                raise SlopError(
                    f"{where}:{lineno}: level-{level} description has no level-{level - 1} "
                    f"block to describe"
                )
            size = len(children)
            node = Node(
                level=level,
                desc_lines=[text_line],
                children=children,
                lineno=lineno,
                desc_lead=lead,
            )
            pending[level - 1] = []

        _check_block_size(where, lineno, level, size, n, previous_size.get(level))
        if size:
            previous_size[level] = size
        pending.setdefault(level, []).append(node)
        last_node = node

    if open_code:
        raise SlopError(
            f"{where}: code starting at line {open_code_line} is not followed by a "
            f"level-1 description"
        )

    levels = sorted(level for level, nodes in pending.items() if nodes)
    if not levels:
        raise SlopError(f"{where}: document contains no descriptions")
    top = levels[-1]
    if len(levels) > 1:
        orphan = levels[0]
        raise SlopError(
            f"{where}: {len(pending[orphan])} level-{orphan} block(s) at end of file have "
            f"no level-{orphan + 1} super description"
        )
    roots = pending[top]
    if len(roots) != 1:
        raise SlopError(
            f"{where}: document has {len(roots)} level-{top} blocks; a single root is "
            f"required (add a level-{top + 1} super description)"
        )

    return Document(
        lang=lang,
        n=n,
        root=roots[0],
        form=form,
        prefix=prefix,
        path=Path(path) if path else None,
    )


def load(path: str | Path) -> Document:
    return parse(Path(path).read_text(encoding="utf-8"), path)
