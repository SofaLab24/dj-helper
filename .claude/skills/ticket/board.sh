#!/usr/bin/env bash
# The board: https://github.com/users/SofaLab24/projects/2
#   board.sh                          what is open, column by column
#   board.sh 9 Status "In progress"   puts #9 into that column, and on the board if it isn't there yet
#   board.sh 9 Priority P1            the same for Priority and Size
set -euo pipefail
owner=SofaLab24 board=2

if [ $# = 0 ]; then
  # Not `gh project item-list`: that costs 101 of the 5000 points an hour that all agents share, and this one 1
  gh api graphql --paginate -f owner=$owner -F board=$board -f query='query($owner: String!, $board: Int!, $endCursor: String) {
    user(login: $owner) { projectV2(number: $board) { items(first: 100, after: $endCursor) { pageInfo { hasNextPage endCursor } nodes {
      content { ... on Issue { number title } ... on PullRequest { number title } }
      status: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
      priority: fieldValueByName(name: "Priority") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
      size: fieldValueByName(name: "Size") { ... on ProjectV2ItemFieldSingleSelectValue { name } } } } } } }' \
    --jq '.data.user.projectV2.items.nodes[] | "\(.status.name)\t\(.priority.name // "-")\t\(.size.name // "-")\t\(.content.number)\t\(.content.title)"' |
    sort -t $'\t' -k2,2 -k4,4n | awk -F'\t' '{ rows[$1] = rows[$1] "  #" $4 " " $2 " " $3 "  " $5 "\n" }
      END { n = split("In progress,In review,Ready,Backlog", columns, ","); for (i = 1; i <= n; i++) printf "%s:\n%s", columns[i], rows[columns[i]] }'
  exit
fi

[ $# = 3 ] || { echo 'board.sh <number> <Status|Priority|Size> <value>' >&2; exit 1; }
read -r field option < <(gh project field-list $board --owner $owner --format json --jq \
  ".fields[] | select(.name == \"$2\") | \"\(.id) \(.options[]? | select(.name == \"$3\").id)\"") || { echo "The board has no $2 called $3" >&2; exit 1; }
item=$(gh project item-add $board --owner $owner --url "$(gh issue view "$1" --json url --jq .url)" --format json --jq .id)
project=$(gh project view $board --owner $owner --format json --jq .id)
gh project item-edit --id "$item" --project-id "$project" --field-id "$field" --single-select-option-id "$option" > /dev/null
echo "#$1: $2 is $3"
