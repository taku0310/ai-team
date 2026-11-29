#!/usr/bin/env bash
# main にブランチ保護を設定する（GitHub CLI が必要。リポジトリの管理者が実行する）。
#
#   bash scripts/setup/protect_main.sh              # 今いるリポジトリ
#   bash scripts/setup/protect_main.sh owner/name   # リポジトリを指定
#
# 中身:
# - PR を必須にする。一人で開発する前提なので、承認者の数は 0
# - CI の "check" ジョブ（.github/workflows/ci.yml）の合格を必須にする
# - force push とブランチの削除を禁止する
# - 管理者にも同じ規則を適用する（緊急で外すときは、GitHub の Settings → Branches から）
# 非公開のリポジトリでは、GitHub の有料プランでないとブランチ保護を使えない。
set -euo pipefail

repo="${1:-$(gh repo view --json nameWithOwner -q .nameWithOwner)}"

gh api -X PUT "repos/${repo}/branches/main/protection" -H "Accept: application/vnd.github+json" --input - <<'JSON'
{
  "required_status_checks": {"strict": false, "checks": [{"context": "check"}]},
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 0, "dismiss_stale_reviews": false, "require_code_owner_reviews": false},
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON

echo "main を保護しました: ${repo}"
