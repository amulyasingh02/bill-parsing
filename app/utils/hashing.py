from __future__ import annotations

import hashlib
from typing import BinaryIO


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_sha256_hasher():
    return hashlib.sha256()


def hash_file(file_obj: BinaryIO, *, chunk_size_bytes: int) -> str:
    hasher = new_sha256_hasher()

    while True:
        chunk = file_obj.read(chunk_size_bytes)
        if not chunk:
            break

        hasher.update(chunk)

    return hasher.hexdigest()
