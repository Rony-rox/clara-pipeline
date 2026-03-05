#!/usr/bin/env python3
"""
Run pipeline for a single account.
Usage:
  python run_single.py --account ACT001 --stage a           # Demo -> v1
  python run_single.py --account ACT001 --stage b           # Onboarding -> v2
  python run_single.py --account ACT001 --stage both        # Run both
  python run_single.py --account ACT001 --transcript path/to/file.txt --stage a
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pipeline import (
    run_pipeline_a, run_pipeline_b, get_gemini_model,
    TRANSCRIPTS_DIR, log
)

def main():
    parser = argparse.ArgumentParser(description="Run Clara pipeline for a single account")
    parser.add_argument("--account", required=True, help="Account ID e.g. ACT001")
    parser.add_argument("--stage", choices=["a", "b", "both"], default="both")
    parser.add_argument("--demo-transcript", help="Override demo transcript path")
    parser.add_argument("--onboarding-transcript", help="Override onboarding transcript path")
    args = parser.parse_args()

    if not os.environ.get("GEMINI_API_KEY"):
        print("❌ GEMINI_API_KEY not set. Run: export GEMINI_API_KEY=your_key_here")
        sys.exit(1)

    model = get_gemini_model()
    account_id = args.account.upper()

    if args.stage in ("a", "both"):
        demo_path = Path(args.demo_transcript) if args.demo_transcript else TRANSCRIPTS_DIR / f"demo_{account_id}.txt"
        if not demo_path.exists():
            print(f"❌ Demo transcript not found: {demo_path}")
            sys.exit(1)
        print(f"▶ Running Pipeline A for {account_id}...")
        run_pipeline_a(account_id, demo_path, model)
        print(f"✅ Pipeline A complete for {account_id}")

    if args.stage in ("b", "both"):
        onboarding_path = Path(args.onboarding_transcript) if args.onboarding_transcript else TRANSCRIPTS_DIR / f"onboarding_{account_id}.txt"
        if not onboarding_path.exists():
            print(f"❌ Onboarding transcript not found: {onboarding_path}")
            sys.exit(1)
        print(f"▶ Running Pipeline B for {account_id}...")
        run_pipeline_b(account_id, onboarding_path, model)
        print(f"✅ Pipeline B complete for {account_id}")

if __name__ == "__main__":
    main()
