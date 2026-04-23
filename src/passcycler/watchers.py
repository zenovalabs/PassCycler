from __future__ import annotations

from pathlib import Path


class FileTailReader:
    def __init__(self, path: str):
        self.path = Path(path)
        self.offset = 0

    def read_new_lines(self) -> list[str]:
        if not self.path.exists():
            return []

        current_size = self.path.stat().st_size
        if current_size < self.offset:
            self.offset = 0

        with self.path.open("r", encoding="utf-8", errors="replace") as handle:
            handle.seek(self.offset)
            lines = handle.readlines()
            self.offset = handle.tell()
        return [line.rstrip("\n") for line in lines]
