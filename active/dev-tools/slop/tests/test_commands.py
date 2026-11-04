import pytest

from slop.cli import main

HEADER = "# slop: lang=python n=2\n"

DEMO = (
    HEADER
    + "def clamp(value, low, high):\n"
    + "    return max(low, min(value, high))\n"
    + "#: clamp value into the inclusive low..high range\n"
    + "\n"
    + "LIMIT = 10\n"
    + "#: the shared limit\n"
    + "#:: one helper and one constant\n"
)

INDENTED = (
    HEADER
    + "if ready:\n"
    + "    pass\n"
    + "#: outer gate\n"
    + "\n"
    + "    a = 1\n"
    + "    b = 2\n"
    + "    #: inner assignments\n"
    + "#:: gate plus assignments\n"
)


def write(path, text):
    path.write_text(text)
    return path


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_strip_and_rebuild_round_trip(workspace, capsys):
    source = write(workspace / "demo.py", DEMO)
    assert main(["seal", "demo.py"]) == 0
    assert main(["strip", "demo.py"]) == 0
    skeleton = workspace / ".slop/skeletons/demo.py.slop"
    assert skeleton.exists()
    assert "def clamp" not in skeleton.read_text()
    capsys.readouterr()

    assert main(["rebuild", str(skeleton)]) == 0
    assert (workspace / ".slop/skeletons/demo.py").read_text() == source.read_text()


def test_rebuild_preserves_indentation(workspace):
    write(workspace / "nested.py", INDENTED)
    assert main(["seal", "nested.py"]) == 0
    assert main(["strip", "nested.py"]) == 0
    skeleton = workspace / ".slop/skeletons/nested.py.slop"
    assert "    #: inner assignments" in skeleton.read_text()

    assert main(["rebuild", str(skeleton)]) == 0
    assert (workspace / ".slop/skeletons/nested.py").read_text() == INDENTED


def test_rebuild_reports_descriptions_that_need_writing(workspace, capsys):
    write(workspace / "demo.py", DEMO)
    assert main(["strip", "demo.py"]) == 0
    capsys.readouterr()

    assert main(["rebuild", str(workspace / ".slop/skeletons/demo.py.slop")]) == 1
    output = capsys.readouterr().out
    assert "MISSING" in output
    assert "clamp value into the inclusive" in output


def test_rebuild_rejects_documents_that_still_have_code(workspace):
    write(workspace / "demo.py", DEMO)
    assert main(["seal", "demo.py"]) == 0
    assert main(["rebuild", "demo.py"]) == 2


def test_seal_flags_description_collisions(workspace, capsys):
    write(workspace / "a.py", HEADER + "x = 1\n#: add one\n")
    write(workspace / "b.py", HEADER + "x = 2\n#: add one\n")
    assert main(["seal", "a.py"]) == 0
    capsys.readouterr()

    assert main(["seal", "a.py", "b.py"]) == 1
    output = capsys.readouterr().out
    assert "collision" in output
    assert "same description, different derivation" in output


def test_identical_descriptions_share_one_derivation(workspace, capsys):
    body = "x = 1\n#: add one\n"
    write(workspace / "a.py", HEADER + body)
    write(workspace / "b.py", HEADER + body)
    write(workspace / "c.py", HEADER + body)
    capsys.readouterr()

    assert main(["seal", "a.py", "b.py", "c.py"]) == 0
    entries = list((workspace / ".slop/store").glob("*/*.json"))
    assert len(entries) == 1
    assert '"a.py:3"' in entries[0].read_text()
    assert '"c.py:3"' in entries[0].read_text()


def test_check_warns_about_unsealed_and_noncanonical(workspace, capsys):
    write(workspace / "ragged.py", HEADER + "    x = 1\n      #: add one\n")
    capsys.readouterr()

    assert main(["check", "ragged.py"]) == 0
    output = capsys.readouterr().out
    assert "not in canonical form" in output
    assert "unsealed" in output

    assert main(["check", "--strict", "ragged.py"]) == 1


def test_check_detects_code_that_drifted_from_the_store(workspace, capsys):
    source = write(workspace / "a.py", HEADER + "x = 1\n#: add one\n")
    assert main(["seal", "a.py"]) == 0
    source.write_text(HEADER + "x = 2\n#: add one\n")
    capsys.readouterr()

    assert main(["check", "a.py"]) == 1
    assert "disagrees" in capsys.readouterr().out


def test_fmt_rewrites_only_when_needed(workspace, capsys):
    source = write(workspace / "ragged.py", HEADER + "    x = 1\n      #: add one\n")
    assert main(["fmt", "--check", "ragged.py"]) == 1
    assert main(["fmt", "ragged.py"]) == 0
    assert source.read_text() == HEADER + "    x = 1\n    #: add one\n"
    assert main(["fmt", "--check", "ragged.py"]) == 0


def test_tree_prints_every_level(workspace, capsys):
    write(workspace / "demo.py", DEMO)
    assert main(["tree", "demo.py"]) == 0
    output = capsys.readouterr().out
    assert "L2" in output
    assert "L1" in output
    assert "unsealed" in output


def test_check_rejects_broken_structure(workspace):
    write(workspace / "broken.py", HEADER + "a = 1\nb = 2\nc = 3\n#: three lines\n")
    assert main(["check", "broken.py"]) == 2
