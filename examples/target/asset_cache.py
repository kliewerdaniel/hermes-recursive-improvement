"""Minimal isolated reproduction of the generated-asset cache in hermes-local-video-studio.

The real studio keys generated assets by asset id in workdir/assets.json and
reuses the cached path whenever the file exists. This copy preserves that
behavior with a deterministic local PNG generator so the cache logic can be
tested without a model server.

Bug under test: the cache key is the asset id, not the generation request.
Changing the prompt, dimensions, or seed reuses the old image.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import zlib


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def png_bytes(color, width: int, height: int) -> bytes:
    """A solid-color PNG, generated with the standard library only."""
    raw = b"".join(b"\x00" + bytes(color) * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(raw, 9))
            + _chunk(b"IEND", b""))


def request_fingerprint(prompt: str, width: int, height: int, seed: int) -> str:
    payload = json.dumps(
        {"prompt": prompt, "width": width, "height": height, "seed": seed},
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _color(fingerprint: str):
    value = int(fingerprint, 16) % (1 << 24)
    return ((value >> 16) & 255, (value >> 8) & 255, value & 255)


class AssetCache:
    def __init__(self, root: str):
        self.root = root
        self.path = os.path.join(root, "assets.json")
        self._cache = {}
        if os.path.isfile(self.path):
            try:
                with open(self.path, encoding="utf-8") as fh:
                    self._cache = json.load(fh)
            except (OSError, ValueError):
                self._cache = {}

    def get(self, key: str):
        return self._cache.get(key)

    def put(self, key: str, path: str, meta: dict) -> None:
        # Baseline: the entry is keyed by asset id and stores no request
        # fingerprint, so a different generation request cannot invalidate it.
        self._cache[key] = {"path": path, "sha256": meta["sha256"]}
        os.makedirs(self.root, exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(self._cache, fh, indent=2, sort_keys=True)


def render(prompt: str, width: int = 64, height: int = 64, seed: int = 0,
           cache_root: str = ".cache", force: bool = False) -> dict:
    cache = AssetCache(cache_root)
    key = "main"  # BUG: asset id, not the generation request
    entry = cache.get(key)
    if entry and not force and os.path.isfile(entry["path"]):
        return {
            "path": entry["path"],
            "reused": True,
            "sha256": entry["sha256"],
            "request": {"prompt": prompt, "width": width, "height": height, "seed": seed},
        }

    fingerprint = request_fingerprint(prompt, width, height, seed)
    color = _color(fingerprint)
    data = png_bytes(color, width, height)
    os.makedirs(cache_root, exist_ok=True)
    path = os.path.join(cache_root, "asset.png")
    with open(path, "wb") as fh:
        fh.write(data)
    digest = hashlib.sha256(data).hexdigest()
    cache.put(key, path, {"sha256": digest})
    return {
        "path": path,
        "reused": False,
        "sha256": digest,
        "request": {"prompt": prompt, "width": width, "height": height, "seed": seed},
    }
