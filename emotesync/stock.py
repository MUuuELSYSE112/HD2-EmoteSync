# SPDX-License-Identifier: MPL-2.0
"""Read only the stock Windows DSAR bundles needed for a salute patch."""

import struct
from bisect import bisect_right
from contextlib import ExitStack
from pathlib import Path

from .common import MIB, Invalid, require, resource_name, u32, u64


def _read(file, offset, size):
    require(0 <= size <= 128 * MIB and offset >= 0, "Out-of-bounds bundle read")
    file.seek(offset)
    data = file.read(size)
    require(len(data) == size, f"Truncated {Path(file.name).name}")
    return data


class Bundle:
    """Random access in decompressed coordinates, with a one-block cache."""

    def __init__(self, file):
        self.file = file
        size = file.seek(0, 2)
        head = _read(file, 0, 32)
        require(head[:4] == b"DSAR", "Expected a DSAR bundle")
        count = u32(head, 8)
        require(0 < count <= 2_000_000 and 32 + count * 32 <= size, "Invalid DSAR directory")
        entries = _read(file, 32, count * 32)
        self.blocks = list(struct.iter_unpack("<QQIIB7x", entries))
        self.starts = []
        end = 0
        for start, packed, n, m, _ in self.blocks:
            require(
                start >= end and n and m and 32 + count * 32 <= packed <= size - m,
                "Invalid DSAR extent",
            )
            self.starts.append(start)
            end = start + n
        self.size = end
        self.cache = (-1, b"")

    def block(self, i):
        if self.cache[0] == i:
            return self.cache[1]
        _, offset, n, m, kind = self.blocks[i]
        require(max(n, m) <= 64 * MIB, "DSAR block too large")
        data = _read(self.file, offset, m)
        if kind == 3:
            try:
                from lz4.block import LZ4BlockError, decompress
            except ImportError as e:
                raise Invalid("Install lz4 with python -m pip install -r requirements.txt") from e
            try:
                data = decompress(data, uncompressed_size=n)
            except LZ4BlockError as e:
                raise Invalid("Damaged LZ4 block in game data") from e
        else:
            require(kind == 0, f"Unsupported DSAR compression {kind}")
        require(len(data) == n, "Bad decompressed length")
        self.cache = (i, data)
        return data

    def read(self, start, size):
        require(
            0 <= size <= 128 * MIB and 0 <= start <= self.size - size, "DSAR range out of bounds"
        )
        i = bisect_right(self.starts, start) - 1
        data = bytearray()
        while len(data) < size:
            require(0 <= i < len(self.blocks), "Missing DSAR block")
            block = self.block(i)
            rel = start + len(data) - self.starts[i]
            require(0 <= rel < len(block), "Gap between DSAR blocks")
            data.extend(block[rel : rel + size - len(data)])
            i += 1
        return bytes(data)


class Stock:
    """Read the DSAA directory once; never search or load installed mod files."""

    def __init__(self, root):
        self.root = Path(root)
        self.stack = ExitStack()
        self.opened = {}
        self.packages = {}
        with (self.root / "bundles.nxa").open("rb") as f:
            index = Bundle(f)
            raw = index.read(0, index.size)
        require(raw[:4] == b"DSAA" and u32(raw, 8) == len(raw), "Unsupported bundles.nxa index")
        count = u32(raw, 16)
        require(24 + count * 24 <= len(raw), "Invalid package count")
        self.raw = raw
        for i in range(count):
            size, name, n, at = struct.unpack_from("<QIII", raw, 24 + i * 24)
            require(name < len(raw) and at + n * 16 <= len(raw), "Bad package entry")
            if raw[name + 16 : name + 17] != b"\0":
                continue
            key = raw[name : name + 16].decode("ascii")
            if len(key) == 16 and all(c in "0123456789abcdef" for c in key):
                require(key not in self.packages, "Duplicate stock archive")
                self.packages[key] = size, n, at

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stack.close()

    def _part(self, number):
        if number not in self.opened:
            f = self.stack.enter_context((self.root / f"bundles.{number:02d}.nxa").open("rb"))
            self.opened[number] = Bundle(f)
        return self.opened[number]

    def read(self, package, start, length):
        require(package in self.packages, f"Stock archive {package} not found")
        size, n, at = self.packages[package]
        require(
            0 <= length <= 128 * MIB and 0 <= start <= size - length, "Archive range out of bounds"
        )
        # Find the last logical span starting no later than the requested byte.
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            if u64(self.raw, at + 16 * mid) <= start:
                lo = mid + 1
            else:
                hi = mid
        data = bytearray()
        i = lo - 1
        while len(data) < length:
            require(0 <= i < n, "Missing package span")
            pos = at + 16 * i
            left, offset, num = struct.unpack_from("<QI3xB", self.raw, pos)
            right = u64(self.raw, pos + 16) if i + 1 < n else size
            current = start + len(data)
            require(left <= current < right <= size, "Invalid package span")
            chunk = min(right - current, length - len(data))
            data.extend(self._part(num).read(offset + current - left, chunk))
            i += 1
        return bytes(data)

    def directory(self, package):
        magic, types, files = struct.unpack("<III", self.read(package, 0, 12))
        require(
            magic == 0xF0000011 and types <= 4096 and files <= 400000, "Unrecognized HD2 archive"
        )
        start = 72 + types * 32
        table = self.read(package, start, files * 80)
        size = self.packages[package][0]
        rows = {}
        for f, t, off, n in struct.iter_unpack("<QQQ32xI20x", table):
            require(
                (f, t) not in rows and start + len(table) <= off <= size - n,
                "Bad stock resource table",
            )
            rows[f, t] = off, n
        return rows

    def select(self, package, keys):
        rows = self.directory(package)
        result = {}
        for key in keys:
            require(key in rows, f"Missing stock {resource_name(key)} in {package}")
            result[key] = self.read(package, *rows[key])
        return result
