#!/usr/bin/env bash
# Usage: scripts/publish.sh <output-folder> "<commit message>"
# Rebuilds the commit on top of the latest main each attempt, so parallel jobs can't conflict.
set -u
OUT="$1"; MSG="$2"
git config user.name "impactnba-bot"
git config user.email "actions@users.noreply.github.com"
for i in 1 2 3 4 5 6; do
  git fetch -q origin main && git reset -q --hard origin/main
  python3 scripts/merge_out.py "$OUT"
  node scripts/build_career.js data || { echo "Career build failed"; exit 1; }
  git add data
  if git diff --cached --quiet; then echo "No changes"; exit 0; fi
  git commit -q -m "$MSG"
  if git push -q origin HEAD:main; then echo "Pushed"; exit 0; fi
  echo "Push rejected (attempt $i); retrying"; sleep $((i * 20))
done
echo "Could not push after retries"; exit 1
