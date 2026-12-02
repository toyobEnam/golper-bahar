#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
গল্পের বাহার - Expired Social Posts Cleaner

কাজ:
1. social/social-posts.json থেকে expiresAt পার হওয়া পোস্ট বাদ দেয়।
2. JSON-এ কোনো পরিবর্তন হলে Git commit করে main branch-এ push করে।
3. কোনো পরিবর্তন না থাকলে কোনো commit/push করে না।

GitHub Actions-এ চালানোর জন্য তৈরি।
বাংলাদেশ সময় রাত ১টা = UTC 19:00।
"""

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


JSON_PATH = Path("social/social-posts.json")
COMMIT_MESSAGE = "Remove expired social posts [skip ci]"


def run_command(command):
    """Run a shell command and stop on failure."""
    result = subprocess.run(
        command,
        check=False,
        text=True,
        capture_output=True
    )

    if result.stdout:
        print(result.stdout.strip())

    if result.stderr:
        print(result.stderr.strip())

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(command)}"
        )

    return result


def parse_expiry(value):
    """Convert ISO expiry text to timezone-aware datetime."""
    if not value:
        return None

    try:
        text = str(value).strip()

        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        dt = datetime.fromisoformat(text)

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(timezone.utc)

    except (ValueError, TypeError):
        return None


def remove_expired_posts():
    if not JSON_PATH.exists():
        print(f"ফাইল পাওয়া যায়নি: {JSON_PATH}")
        return False

    try:
        with JSON_PATH.open("r", encoding="utf-8") as file:
            posts = json.load(file)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            f"{JSON_PATH} valid JSON নয়: {error}"
        )

    if not isinstance(posts, list):
        raise RuntimeError(
            f"{JSON_PATH} একটি JSON array নয়।"
        )

    now = datetime.now(timezone.utc)

    active_posts = []
    expired_count = 0

    for post in posts:
        if not isinstance(post, dict):
            active_posts.append(post)
            continue

        expires_at = parse_expiry(post.get("expiresAt"))

        # Invalid/missing expiresAt-কে সরানো হবে না,
        # যাতে ভুল ডেটার কারণে বৈধ পোস্ট হারিয়ে না যায়।
        if expires_at is not None and expires_at <= now:
            expired_count += 1
            post_id = str(post.get("postId", "")).strip()

            if post_id:
                print(f"Expired Social Post removed: {post_id}")
            else:
                print("Expired Social Post removed: postId পাওয়া যায়নি")

            continue

        active_posts.append(post)

    if expired_count == 0:
        print("কোনো expired Social Post পাওয়া যায়নি।")
        return False

    with JSON_PATH.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(
            active_posts,
            file,
            ensure_ascii=False,
            indent=2
        )
        file.write("\n")

    print(f"মোট {expired_count}টি expired Social Post JSON থেকে মুছে ফেলা হয়েছে।")

    return True


def git_push():
    print("Git status পরীক্ষা করা হচ্ছে...")

    status = run_command(["git", "status", "--short"])

    if not status.stdout.strip():
        print("GitHub-এ push করার মতো কোনো পরিবর্তন নেই।")
        return

    run_command(["git", "config", "user.name", "github-actions[bot]"])
    run_command([
        "git",
        "config",
        "user.email",
        "github-actions[bot]@users.noreply.github.com"
    ])

    run_command(["git", "add", "social/social-posts.json"])

    # Safety check: JSON ছাড়া অন্য কোনো পরিবর্তন এই script commit করবে না।
    staged = run_command(["git", "diff", "--cached", "--name-only"])

    staged_files = [
        line.strip()
        for line in staged.stdout.splitlines()
        if line.strip()
    ]

    if staged_files != ["social/social-posts.json"]:
        raise RuntimeError(
            "অপ্রত্যাশিত staged file পাওয়া গেছে: "
            + ", ".join(staged_files)
        )

    run_command(["git", "commit", "-m", COMMIT_MESSAGE])
    run_command(["git", "push", "origin", "main"])

    print("Expired Social Posts সফলভাবে GitHub-এ push করা হয়েছে।")


def main():
    try:
        changed = remove_expired_posts()

        if not changed:
            print("কোনো Git commit/push প্রয়োজন নেই।")
            return

        git_push()

    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
