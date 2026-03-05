#!/usr/bin/env python3
"""
Diff viewer: Compare v1 and v2 account memos and agent specs.
Usage: python diff_viewer.py --account ACT001
       python diff_viewer.py --all
"""

import argparse
import json
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
OUTPUTS_DIR = BASE_DIR / "outputs" / "accounts"

def deep_diff(v1: dict, v2: dict, path: str = "") -> list:
    """Recursively find differences between two dicts."""
    diffs = []
    all_keys = set(v1.keys()) | set(v2.keys())
    for key in sorted(all_keys):
        full_path = f"{path}.{key}" if path else key
        val1 = v1.get(key, "<missing>")
        val2 = v2.get(key, "<missing>")
        if isinstance(val1, dict) and isinstance(val2, dict):
            diffs.extend(deep_diff(val1, val2, full_path))
        elif val1 != val2:
            diffs.append({"field": full_path, "v1": val1, "v2": val2})
    return diffs

def print_diff(account_id: str):
    v1_path = OUTPUTS_DIR / account_id / "v1" / "account_memo.json"
    v2_path = OUTPUTS_DIR / account_id / "v2" / "account_memo.json"

    if not v1_path.exists():
        print(f"❌ v1 not found for {account_id}")
        return
    if not v2_path.exists():
        print(f"⚠️  v2 not found for {account_id} (Pipeline B not run yet)")
        return

    with open(v1_path) as f:
        v1 = json.load(f)
    with open(v2_path) as f:
        v2 = json.load(f)

    diffs = deep_diff(v1, v2)
    # Filter out metadata-only diffs
    diffs = [d for d in diffs if d["field"] not in ("pipeline_version", "created_at", "updated_at")]

    print(f"\n{'='*60}")
    print(f"DIFF: {account_id} — {v2.get('company_name', '')}")
    print(f"{'='*60}")
    if not diffs:
        print("  No substantive changes found.")
    for d in diffs:
        print(f"\n  Field: {d['field']}")
        print(f"  v1:    {json.dumps(d['v1'])}")
        print(f"  v2:    {json.dumps(d['v2'])}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--account", help="Account ID e.g. ACT001")
    parser.add_argument("--all", action="store_true", help="Diff all accounts")
    args = parser.parse_args()

    if args.all:
        for account_dir in sorted(OUTPUTS_DIR.iterdir()):
            if account_dir.is_dir():
                print_diff(account_dir.name)
    elif args.account:
        print_diff(args.account.upper())
    else:
        print("Usage: python diff_viewer.py --account ACT001  OR  --all")

if __name__ == "__main__":
    main()
