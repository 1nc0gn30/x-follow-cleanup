"""Load following, followers, signals, and allowlists from JSON or CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from x_follow_cleanup.models import Account, EngagementSignals, FollowerProfile


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _unwrap_list(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("data", "users", "accounts", "items", "following", "followers"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    raise ValueError("Expected a JSON list of accounts")


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_raw_rows(path: str | Path) -> list[dict[str, Any]]:
    file_path = Path(path)
    if file_path.suffix.lower() == ".csv":
        return _read_csv(file_path)
    return _unwrap_list(_read_json(file_path))


def load_accounts(path: str | Path, *, you_follow: bool = True) -> list[Account]:
    return [Account.from_mapping(row, you_follow=you_follow) for row in load_raw_rows(path)]


def load_followers(path: str | Path) -> list[FollowerProfile]:
    return [FollowerProfile.from_mapping(row) for row in load_raw_rows(path)]


def load_signals(path: str | Path) -> dict[str, EngagementSignals]:
    file_path = Path(path)
    loaded: dict[str, EngagementSignals] = {}
    if file_path.suffix.lower() == ".csv":
        for row in _read_csv(file_path):
            account_id = str(row.get("account_id") or row.get("id") or row.get("username") or "")
            if not account_id:
                continue
            loaded[account_id] = EngagementSignals.from_mapping(account_id, row)
            username = str(row.get("username") or "").lstrip("@").lower()
            if username:
                loaded[username] = loaded[account_id]
        return loaded

    payload = _read_json(file_path)
    if isinstance(payload, dict) and "signals" in payload and isinstance(payload["signals"], dict):
        payload = payload["signals"]
    if isinstance(payload, dict):
        for key, value in payload.items():
            if not isinstance(value, dict):
                continue
            account_id = str(value.get("account_id") or value.get("id") or key)
            loaded[account_id] = EngagementSignals.from_mapping(account_id, value)
            username = str(value.get("username") or "").lstrip("@").lower()
            if username:
                loaded[username] = loaded[account_id]
        return loaded
    if isinstance(payload, list):
        for value in payload:
            account_id = str(value.get("account_id") or value.get("id") or "")
            if not account_id:
                continue
            loaded[account_id] = EngagementSignals.from_mapping(account_id, value)
        return loaded
    raise ValueError("Signals file must be a JSON object, list, or CSV")


def load_allowlist(path: str | Path | None) -> set[str]:
    if not path:
        return set()
    file_path = Path(path)
    if not file_path.exists():
        return set()
    if file_path.suffix.lower() == ".json":
        payload = _read_json(file_path)
        if isinstance(payload, dict):
            payload = payload.get("allowlist") or payload.get("handles") or []
        return {str(item).strip().lstrip("@").lower() for item in payload if str(item).strip()}
    handles: set[str] = set()
    for line in file_path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        handles.add(text.lstrip("@").lower())
    return handles


def write_json(path: str | Path, payload: Any) -> None:
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
