from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import List

from app.calc import DCFError, DCFInputs
from app.const import DEFAULT_SAVE_PATH


class WatchlistRepository:
    def __init__(self, file_path: Path = DEFAULT_SAVE_PATH) -> None:
        self.file_path = file_path

    def load_all(self) -> List[DCFInputs]:
        if not self.file_path.exists():
            return []
        try:
            data = json.loads(self.file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise DCFError(f"保存ファイルの読み込みに失敗しました: {self.file_path.name}") from exc

        items: List[DCFInputs] = []
        for item in data:
            items.append(DCFInputs(**item))
        return items

    def save_all(self, items: List[DCFInputs]) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(item) for item in items]
        self.file_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def upsert(self, item: DCFInputs) -> None:
        items = self.load_all()
        replaced = False
        for i, existing in enumerate(items):
            if existing.company_name == item.company_name:
                items[i] = item
                replaced = True
                break
        if not replaced:
            items.append(item)
        items.sort(key=lambda x: x.company_name.lower())
        self.save_all(items)

    def delete(self, company_name: str) -> None:
        items = [item for item in self.load_all() if item.company_name != company_name]
        self.save_all(items)
