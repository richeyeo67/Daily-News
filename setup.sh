#!/usr/bin/env bash
#
# setup.sh — push this project to a new GitHub repo and prep the workflow.
#
# Prerequisites (one-time):
#   • git          — https://git-scm.com
#   • GitHub CLI   — https://cli.github.com   (run `gh auth login` once)
#
# Usage:
#   bash setup.sh                 # creates a private repo named "daily-tech-news"
#   bash setup.sh my-repo-name    # custom repo name
#
# This does NOT set your Gmail secrets or run the workflow — those steps are
# printed at the end for you to do yourself (the app password must never be
# pasted anywhere but GitHub's own Secrets page).

set -euo pipefail

REPO_NAME="${1:-daily-tech-news}"
VISIBILITY="--private"     # change to --public if you prefer

# --- sanity checks ----------------------------------------------------------
command -v git >/dev/null || { echo "❌ git not found. Install git first."; exit 1; }
command -v gh  >/dev/null || { echo "❌ GitHub CLI (gh) not found. Install from https://cli.github.com"; exit 1; }

if ! gh auth status >/dev/null 2>&1; then
  echo "❌ Not logged in to GitHub CLI. Run:  gh auth login"
  exit 1
fi

# must be run from the project folder
[ -f "daily_news.py" ] || { echo "❌ Run this from inside the daily-tech-news folder (daily_news.py not found)."; exit 1; }

# --- git init + first commit ------------------------------------------------
if [ ! -d .git ]; then
  git init -q
  git branch -M main
fi

# .gitignore so local caches / secrets never get committed
cat > .gitignore <<'EOF'
__pycache__/
*.pyc
.env
EOF

git add .
if git diff --cached --quiet; then
  echo "ℹ️  Nothing new to commit."
else
  git commit -q -m "Daily tech/science/AI news report"
  echo "✅ Committed project files."
fi

# --- create repo + push -----------------------------------------------------
if gh repo view "$REPO_NAME" >/dev/null 2>&1; then
  echo "ℹ️  Repo '$REPO_NAME' already exists — pushing to it."
  git remote get-url origin >/dev/null 2>&1 || \
    git remote add origin "$(gh repo view "$REPO_NAME" --json url -q .url).git"
  git push -u origin main
else
  gh repo create "$REPO_NAME" $VISIBILITY --source=. --push
  echo "✅ Created and pushed to $REPO_NAME."
fi

REPO_URL="$(gh repo view "$REPO_NAME" --json url -q .url)"

# --- next steps -------------------------------------------------------------
cat <<EOF

────────────────────────────────────────────────────────────
✅ Repo is live:  $REPO_URL

Do these two things yourself (≈3 min):

1) Create a Gmail App Password (do NOT paste it into any chat/terminal):
     Google Account → Security → 2-Step Verification (must be ON)
                    → App passwords → create one, copy the 16 chars

2) Add the secrets (opens your browser to the right page):
     gh secret set MAIL_USERNAME      --repo $REPO_NAME   # your gmail address
     gh secret set MAIL_APP_PASSWORD  --repo $REPO_NAME   # the 16-char app password
   (each command will prompt you to paste the value — it is never echoed)

3) Test it now:
     gh workflow run "Daily News Report" --repo $REPO_NAME
   then watch it here:  $REPO_URL/actions

The 7:00 AM SGT schedule starts automatically once the workflow file is on
the main branch (it now is). Reports will appear in:  $REPO_URL/tree/main/reports
────────────────────────────────────────────────────────────
EOF
