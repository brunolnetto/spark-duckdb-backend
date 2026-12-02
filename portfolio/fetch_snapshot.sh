#!/usr/bin/env bash
# Read-only: captures the GitHub issue/PR portfolio into portfolio/snapshot/.
# Never mutates GitHub. Requires an authenticated `gh`.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$here/snapshot"
mkdir -p "$out"
repo="${REPO:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"
owner="${repo%/*}"; name="${repo#*/}"

issue_query='query($owner:String!,$name:String!,$cursor:String){ repository(owner:$owner,name:$name){
 issues(first:50, after:$cursor, orderBy:{field:CREATED_AT,direction:ASC}){ pageInfo{hasNextPage endCursor}
  nodes{ number title state stateReason createdAt closedAt updatedAt body url
   labels(first:30){nodes{name}} milestone{title} assignees(first:5){nodes{login}}
   parent{number} subIssues(first:50){nodes{number}}
   blockedBy(first:50){nodes{number}} blocking(first:50){nodes{number}}
   comments(first:100){nodes{author{login} body createdAt}}
   closedByPullRequestsReferences(first:10, includeClosedPrs:true){nodes{number state merged}}
  }}}}'
pr_query='query($owner:String!,$name:String!,$cursor:String){ repository(owner:$owner,name:$name){
 pullRequests(first:50, after:$cursor, orderBy:{field:CREATED_AT,direction:ASC}){ pageInfo{hasNextPage endCursor}
  nodes{ number title state isDraft mergedAt createdAt headRefName baseRefName reviewDecision body url
   closingIssuesReferences(first:20){nodes{number}}
   commits(last:1){nodes{commit{oid statusCheckRollup{state}}}} }}}}'

page() { # $1=query $2=connection name $3=output file
  local cur="" tmp; tmp="$(mktemp)"; echo '[]' > "$3"
  while :; do
    if [ -z "$cur" ]; then gh api graphql -f query="$1" -f owner="$owner" -f name="$name" > "$tmp"
    else gh api graphql -f query="$1" -f owner="$owner" -f name="$name" -f cursor="$cur" > "$tmp"; fi
    jq -s ".[0] + .[1].data.repository.$2.nodes" "$3" "$tmp" > "$3.next" && mv "$3.next" "$3"
    [ "$(jq -r ".data.repository.$2.pageInfo.hasNextPage" "$tmp")" = true ] || break
    cur="$(jq -r ".data.repository.$2.pageInfo.endCursor" "$tmp")"
  done; rm -f "$tmp"
}
page "$issue_query" issues "$out/issues.json"
page "$pr_query" pullRequests "$out/pull_requests.json"
gh label list --repo "$repo" --limit 200 --json name,description,color > "$out/labels.json"
gh api "repos/$repo/milestones?state=all" > "$out/milestones.json"
main_sha="$(gh api "repos/$repo/commits/HEAD" --jq .sha)"
jq -n --arg repo "$repo" --arg at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --arg sha "$main_sha" \
  '{repo:$repo, captured_at:$at, default_branch_head:$sha, source:"gh api graphql (read-only)"}' > "$out/meta.json"
echo "snapshot: $(jq length "$out/issues.json") issues, $(jq length "$out/pull_requests.json") PRs -> $out"
