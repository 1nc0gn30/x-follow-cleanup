"""JSON/CSV loading and the CLI sample run."""

import json
from pathlib import Path

from x_follow_cleanup.cli import main
from x_follow_cleanup.io import load_accounts, load_allowlist, load_signals


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def test_load_json_and_csv_accounts(tmp_path: Path):
    json_path = tmp_path / "following.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "id": "11",
                    "username": "alpha_notes",
                    "name": "Alpha",
                    "follows_you": False,
                }
            ]
        ),
        encoding="utf-8",
    )
    csv_path = tmp_path / "following.csv"
    csv_path.write_text(
        "id,username,name,follows_you\n12,beta_notes,Beta,true\n",
        encoding="utf-8",
    )
    json_accounts = load_accounts(json_path, you_follow=True)
    csv_accounts = load_accounts(csv_path, you_follow=True)
    assert json_accounts[0].username == "alpha_notes"
    assert csv_accounts[0].follows_you is True


def test_load_allowlist_accepts_handles_with_or_without_at(tmp_path: Path):
    path = tmp_path / "allowlist.txt"
    path.write_text("@Trusted_Peer\nkeep_me\n", encoding="utf-8")
    allowlist = load_allowlist(path)
    assert allowlist == {"trusted_peer", "keep_me"}


def test_load_signals_from_json(tmp_path: Path):
    path = tmp_path / "signals.json"
    path.write_text(
        json.dumps(
            {
                "11": {
                    "likes_on_your_posts": 2,
                    "signals_complete": True,
                }
            }
        ),
        encoding="utf-8",
    )
    signals = load_signals(path)
    assert signals["11"].likes_on_your_posts == 2


def test_cli_classify_sample_data_writes_all_categories(tmp_path: Path):
    out = tmp_path / "classified.json"
    code = main(
        [
            "classify",
            "--following",
            str(EXAMPLES / "following.sample.json"),
            "--followers",
            str(EXAMPLES / "followers.sample.json"),
            "--signals",
            str(EXAMPLES / "signals.sample.json"),
            "--allowlist",
            str(EXAMPLES / "allowlist.example.txt"),
            "--config",
            str(EXAMPLES / "config.example.json"),
            "--self-id",
            "9000",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    rows = json.loads(out.read_text(encoding="utf-8"))
    categories = {row["category"] for row in rows}
    assert "KEEP_PROTECTED" in categories
    assert "KEEP_ENGAGED" in categories
    assert "CANDIDATE" in categories
    assert "USER_DECIDES" in categories
    usernames = {row["username"] for row in rows}
    assert "sample_self" not in usernames or any(
        row["username"] == "sample_self" and row["category"] == "KEEP_PROTECTED"
        for row in rows
    )


def test_cli_sample_run_writes_queue(tmp_path: Path):
    out_dir = tmp_path / "out"
    code = main(["sample-run", "--out-dir", str(out_dir)])
    assert code == 0
    queue = json.loads((out_dir / "queue.json").read_text(encoding="utf-8"))
    assert queue["items"]
    assert all(item["status"] == "pending_review" for item in queue["items"])
    classified = json.loads((out_dir / "classified.json").read_text(encoding="utf-8"))
    assert classified
