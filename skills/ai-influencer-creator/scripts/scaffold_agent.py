#!/usr/bin/env python3
"""Scaffold a new AI Influencer agent folder structure."""

import sys
import os
from datetime import datetime

def create_agent(name: str):
    if not name.strip() or os.path.basename(name) != name or name in (".", ".."):
        raise ValueError("Supply a character name without path components.")
    base = os.path.expanduser(f"characters/{name}")

    dirs = [
        f"{base}/reference/additional-refs",
        f"{base}/docs",
        f"{base}/storyline",
        f"{base}/content/posts",
        f"{base}/content/drafts",
    ]

    for d in dirs:
        os.makedirs(d, exist_ok=True)
        print(f"  ✓ {d}")

    # Create accounts.md stub
    if os.path.exists(f"{base}/docs/accounts.md"):
        return base
    with open(f"{base}/docs/accounts.md", "x") as f:
        f.write(f"# Accounts — {name}\n\n")
        f.write(f"> Created: {datetime.now().strftime('%Y-%m-%d')}\n\n")
        f.write("## Gmail\n- Email: \n\n")
        f.write("## Instagram\n- Handle: \n\n")
        f.write("## Twitter / X\n- Handle: \n\n")
        f.write("## TikTok\n- Handle: \n\n")
        f.write("---\n⚠️ NEVER store passwords in this file.\n")

    print(f"\n✅ Agent folder ready: {base}")
    return base

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scaffold_agent.py 'First Last'")
        sys.exit(1)
    create_agent(sys.argv[1])
