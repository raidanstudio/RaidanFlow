#!/usr/bin/env bash
# Create a NEW private repo under the currently authenticated personal account.
set -euo pipefail
cd "$(dirname "$0")/.."
gh auth status >/dev/null 2>&1 || { echo "Run gh auth login first."; exit 1; }
owner=$(gh api user --jq .login)
target="$owner/RaidanFlow"
[[ $(git branch --show-current) == main ]]
[[ $(git rev-list --count HEAD) == 1 ]] || { echo 'Review full history manually.'; exit 1; }
git diff --quiet HEAD
git ls-tree -r --name-only HEAD
read -rp "Create PRIVATE $target with only the displayed initial commit? Type CREATE: " confirm
[[ $confirm == CREATE ]] || exit 1
gh repo create "$target" --private
[[ $(gh repo view "$target" --json visibility --jq .visibility) == PRIVATE ]]
git remote add origin "https://github.com/$target.git"
git -c credential.helper= -c credential.helper="!gh auth git-credential" push -u origin main
