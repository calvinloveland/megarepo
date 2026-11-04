import pytest

from slop.store import CollisionError, DerivationStore


def test_put_and_get_round_trip(tmp_path):
    store = DerivationStore(tmp_path)
    assert store.put("python", 1, "add one", "x = 1", "a.py:3") == "created"
    entry = store.get("python", 1, "add one")
    assert entry is not None
    assert entry["derivation"] == "x = 1"
    assert entry["sources"] == ["a.py:3"]


def test_put_is_idempotent_and_records_sources(tmp_path):
    store = DerivationStore(tmp_path)
    store.put("python", 1, "add one", "x = 1", "a.py:3")
    assert store.put("python", 1, "add one", "x = 1", "b.py:7") == "reused"
    assert store.get("python", 1, "add one")["sources"] == ["a.py:3", "b.py:7"]


def test_same_description_different_code_is_a_collision(tmp_path):
    store = DerivationStore(tmp_path)
    store.put("python", 1, "add one", "x = 1", "a.py:3")
    with pytest.raises(CollisionError, match="description collision"):
        store.put("python", 1, "add one", "x = 2", "b.py:7")


def test_language_and_level_are_part_of_identity(tmp_path):
    store = DerivationStore(tmp_path)
    store.put("python", 1, "add one", "x = 1", "a.py:3")
    assert store.put("python", 2, "add one", "x = 1", "a.py:9") == "created"
    assert store.put("rust", 1, "add one", "let x = 1;", "a.rs:3") == "created"
    assert len(store.entries()) == 3


def test_entries_reads_every_stored_description(tmp_path):
    store = DerivationStore(tmp_path)
    store.put("python", 1, "a", "x = 1", "a.py:1")
    store.put("python", 1, "b", "x = 2", "a.py:2")
    assert sorted(entry["description"] for entry in store.entries()) == ["a", "b"]


def test_same_super_description_with_different_children_collides(tmp_path):
    store = DerivationStore(tmp_path)
    store.put("python", 2, "both pairs", '["a", "b"]', "a.py:9")
    assert store.put("python", 2, "both pairs", '["a", "b"]', "b.py:9") == "reused"
    with pytest.raises(CollisionError):
        store.put("python", 2, "both pairs", '["a", "c"]', "c.py:9")
