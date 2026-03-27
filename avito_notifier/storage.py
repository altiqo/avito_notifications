from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class State:
    last_uid: int = 0
    processed_message_ids: list[str] = field(default_factory=list)


class StateStore:
    def __init__(self, path: Path, max_message_ids: int = 500) -> None:
        self.path = path
        self.max_message_ids = max_message_ids

    def load(self) -> State:
        if not self.path.exists():
            return State()

        with self.path.open("r", encoding="utf-8") as file:
            raw = json.load(file)

        return State(
            last_uid=int(raw.get("last_uid", 0)),
            processed_message_ids=list(raw.get("processed_message_ids", [])),
        )

    def save(self, state: State) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "last_uid": state.last_uid,
            "processed_message_ids": state.processed_message_ids[-self.max_message_ids :],
        }
        with self.path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=True, indent=2)
