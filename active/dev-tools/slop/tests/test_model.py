import json

import pytest

from slop.model import (
    FORM_SKELETON,
    SlopError,
    desc_key,
    parse,
)

HEADER = "# slop: lang=python n=2\n"


def test_parses_two_level_tree():
    document = parse(
        HEADER
        + "a = 1\n"
        + "b = 2\n"
        + "#: assign one and two\n"
        + "c = 3\n"
        + "#: assign three\n"
        + "#:: two integer assignments\n"
    )
    assert document.n == 2
    assert document.lang == "python"
    assert document.root.level == 2
    assert [child.level for child in document.root.children] == [1, 1]
    assert document.root.children[0].code == ["a = 1", "b = 2"]
    assert document.root.children[1].code == ["c = 3"]
    assert document.root.desc == "two integer assignments"


def test_parses_three_levels_and_prefers_greedy_chunks():
    document = parse(
        HEADER
        + "x = 1\n"
        + "y = 2\n"
        + "#: first pair\n"
        + "z = 3\n"
        + "w = 4\n"
        + "#: second pair\n"
        + "#:: first half\n"
        + "p = 5\n"
        + "q = 6\n"
        + "#: third pair\n"
        + "#:: second half\n"
        + "#::: whole file\n"
    )
    assert document.root.level == 3
    assert document.root.desc == "whole file"
    assert len(document.root.children) == 2
    assert [node.level for node in document.nodes()] == [3, 2, 1, 1, 2, 1]


def test_multiline_description_uses_continuation_marker():
    document = parse(
        HEADER
        + "a = 1\n"
        + "b = 2\n"
        + "#: assign one and two,\n"
        + "#:| then stop.\n"
    )
    assert document.root.desc == "assign one and two,\nthen stop."


def test_continuation_without_owner_is_rejected():
    with pytest.raises(SlopError, match="continuation"):
        parse(HEADER + "#:| orphan\n")


def test_too_many_code_lines_is_rejected():
    with pytest.raises(SlopError, match="covers 3 children but n=2"):
        parse(HEADER + "a = 1\nb = 2\nc = 3\n#: three lines\n")


def test_short_block_may_not_be_followed_by_another_block():
    with pytest.raises(SlopError, match="short block"):
        parse(HEADER + "a = 1\n#: one\nb = 2\nc = 3\n#: two\n#:: pair\n")


def test_code_without_description_is_rejected():
    with pytest.raises(SlopError, match="not followed by a"):
        parse(HEADER + "a = 1\nb = 2\n#: pair\nc = 3\n")


def test_level_two_without_children_is_rejected():
    with pytest.raises(SlopError, match="no level-1"):
        parse(HEADER + "#:: nothing to describe\n")


def test_missing_super_description_is_rejected():
    with pytest.raises(SlopError, match="no level-2 super description"):
        parse(
            HEADER
            + "a = 1\nb = 2\n#: pair one\n"
            + "c = 3\nd = 4\n#: pair two\n#:: first half\n"
            + "e = 5\nf = 6\n#: pair three\n"
            + "g = 7\nh = 8\n#: pair four\n"
        )


def test_multiple_roots_are_rejected():
    with pytest.raises(SlopError, match="single root"):
        parse(
            HEADER
            + "a = 1\nb = 2\n#: pair one\n"
            + "c = 3\nd = 4\n#: pair two\n#:: first half\n"
            + "e = 5\nf = 6\n#: pair three\n"
            + "g = 7\nh = 8\n#: pair four\n#:: second half\n"
        )


def test_missing_directive_is_rejected():
    with pytest.raises(SlopError, match="directive"):
        parse("a = 1\nb = 2\n#: pair\n")


def test_unknown_directive_field_is_rejected():
    with pytest.raises(SlopError, match="unknown directive field"):
        parse("# slop: lang=python n=2 colour=red\n" + "a = 1\n#: one\n")


def test_skeleton_form_forbids_code():
    with pytest.raises(SlopError, match="skeleton"):
        parse("# slop: lang=python n=2 form=skeleton\n" + "a = 1\n#: one\n")


def test_stub_skeleton_parses_without_code():
    document = parse("# slop: lang=python n=2 form=skeleton\n#: one\n#: two\n#:: pair\n")
    assert document.form == FORM_SKELETON
    assert [node.level for node in document.nodes()] == [2, 1, 1]
    assert all(node.code == [] for node in document.nodes())


def test_render_is_idempotent_and_canonical():
    text = HEADER + "a = 1\nb = 2\n#: pair\n"
    once = parse(text).render()
    twice = parse(once).render()
    assert once == text
    assert twice == once


def test_render_normalizes_ragged_desc_indentation():
    text = HEADER + "    a = 1\n    b = 2\n      #: pair\n"
    assert parse(text).render() == HEADER + "    a = 1\n    b = 2\n    #: pair\n"


def test_skeleton_render_drops_code_but_keeps_indentation():
    document = parse(
        HEADER
        + "if ready:\n    pass\n#: outer\n    a = 1\n    b = 2\n    #: inner\n#:: both\n"
    )
    document.form = FORM_SKELETON
    skeleton = document.render()
    assert "a = 1" not in skeleton
    assert "    #: inner" in skeleton
    assert parse(skeleton).form == FORM_SKELETON


def test_digest_ignores_code_and_positions():
    left = parse(HEADER + "a = 1\nb = 2\n#: pair\n")
    right = parse(HEADER + "x = 9\ny = 8\n#: pair\n")
    other = parse(HEADER + "a = 1\nb = 2\n#: different\n")
    assert left.digest == right.digest
    assert left.digest != other.digest


def test_desc_key_depends_on_language_and_level():
    assert desc_key("python", 1, "x") != desc_key("python", 2, "x")
    assert desc_key("python", 1, "x") != desc_key("rust", 1, "x")
    assert desc_key("python", 1, "x") == desc_key("python", 1, "x")


def test_super_description_derivation_is_its_child_descriptions():
    document = parse(
        HEADER
        + "a = 1\nb = 2\n#: first pair\n"
        + "c = 3\nd = 4\n#: second pair\n#:: both pairs\n"
    )
    assert json.loads(document.root.derivation()) == ["first pair", "second pair"]


def test_super_description_digest_tracks_children():
    left = parse(HEADER + "a = 1\nb = 2\n#: first\nc = 3\nd = 4\n#: second\n#:: both\n")
    right = parse(HEADER + "a = 1\nb = 2\n#: first\nc = 3\nd = 4\n#: other\n#:: both\n")
    assert left.root.children[0].digest("python") == right.root.children[0].digest("python")
    assert left.digest != right.digest


def test_render_inserts_one_blank_line_between_sections():
    dense = HEADER + "a = 1\nb = 2\n#: first\nc = 3\nd = 4\n#: second\n#:: both\n"
    canonical = HEADER + "a = 1\nb = 2\n#: first\n\nc = 3\nd = 4\n#: second\n#:: both\n"
    assert parse(dense).render() == canonical
    assert parse(canonical).render() == canonical
