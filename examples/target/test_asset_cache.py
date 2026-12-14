import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from asset_cache import render


def test_same_request_reuses_cache(tmp_path):
    first = render("sunrise", cache_root=str(tmp_path))
    second = render("sunrise", cache_root=str(tmp_path))
    assert second["reused"] is True
    assert second["sha256"] == first["sha256"]


def test_prompt_change_regenerates(tmp_path):
    first = render("sunrise", cache_root=str(tmp_path))
    second = render("sunset", cache_root=str(tmp_path))
    assert second["reused"] is False
    assert second["sha256"] != first["sha256"]


def test_dimensions_change_regenerates(tmp_path):
    first = render("sunrise", width=64, height=64, cache_root=str(tmp_path))
    second = render("sunrise", width=128, height=128, cache_root=str(tmp_path))
    assert second["reused"] is False
    assert second["sha256"] != first["sha256"]


def test_seed_change_regenerates(tmp_path):
    first = render("sunrise", seed=1, cache_root=str(tmp_path))
    second = render("sunrise", seed=2, cache_root=str(tmp_path))
    assert second["reused"] is False
    assert second["sha256"] != first["sha256"]


def test_force_regenerates(tmp_path):
    first = render("sunrise", cache_root=str(tmp_path))
    second = render("sunrise", cache_root=str(tmp_path), force=True)
    # Force bypasses the cache; identical requests legitimately produce
    # identical bytes, so assert the bypass, not a content change.
    assert second["reused"] is False
    assert second["sha256"] == first["sha256"]


def test_unchanged_request_still_hits_cache(tmp_path):
    first = render("sunrise", cache_root=str(tmp_path))
    second = render("sunrise", cache_root=str(tmp_path))
    assert second["reused"] is True
    assert second["sha256"] == first["sha256"]
