#!/usr/bin/env bash
# Build the static site, commit, and push to GitHub Pages.
# Auth: set GITHUB_MORNING_BRIEF_TOKEN (fine-grained PAT) in the environment.
# The token is read at push time and is not stored in this repo or in git config.
set -euo pipefail
# Never leak credentials via shell traces
set +x
unset GIT_TRACE GIT_TRACE_SETUP GIT_CURL_VERBOSE GIT_TRACE_PACKET GIT_TRACE_PERFORMANCE
export GIT_TERMINAL_PROMPT=0

cd "$(dirname "$0")"

if [[ -z "${GITHUB_MORNING_BRIEF_TOKEN:-}" ]]; then
  echo "GITHUB_MORNING_BRIEF_TOKEN is not set" >&2
  exit 1
fi

python3 build.py

DATE="${1:-}"
if [[ -z "$DATE" ]]; then
  DATE="$(ls -1 briefs/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9].md 2>/dev/null | sed 's|.*/||;s|\.md$||' | sort | tail -n 1)"
fi
if [[ -z "$DATE" ]]; then
  echo "No briefs/YYYY-MM-DD.md found; pass a date as the first argument." >&2
  exit 1
fi

git add -A

if git diff --cached --quiet; then
  echo "No changes to commit (latest brief $DATE)."
else
  git commit -m "Brief $DATE"
fi

git -c credential.helper='!f(){ echo username=x-access-token; echo password=$GITHUB_MORNING_BRIEF_TOKEN; }; f' \
    push origin main

echo "Pushed main. Site: https://wkx0819-spec.github.io/morning-brief/"
