#!/usr/bin/env bash
# The board: https://github.com/users/SofaLab24/projects/2
#   board.sh                          what is open, column by column
#   board.sh 9 Status "In progress"   puts #9 into that column, and on the board if it isn't there yet
#   board.sh 9 Priority P1            the same for Priority and Size
set -euo pipefail
owner=SofaLab24 board=2

if [ $# = 0 ]; then
  gh project item-list $board --owner $owner --limit 500 --format json --jq '
    ["In progress", "In review", "Ready", "Backlog"] as $columns | .items | . as $all | $columns[] as $c | "\($c):",
    ($all | map(select(.status == $c)) | sort_by(.priority // "P9")[] | "  #\(.content.number) \(.priority // "-") \(.size // "-")  \(.title)")'
  exit
fi

[ $# = 3 ] || { echo 'board.sh <number> <Status|Priority|Size> <value>' >&2; exit 1; }
read -r field option < <(gh project field-list $board --owner $owner --format json --jq \
  ".fields[] | select(.name == \"$2\") | \"\(.id) \(.options[]? | select(.name == \"$3\").id)\"") || { echo "The board has no $2 called $3" >&2; exit 1; }
item=$(gh project item-add $board --owner $owner --url "$(gh issue view "$1" --json url --jq .url)" --format json --jq .id)
project=$(gh project view $board --owner $owner --format json --jq .id)
gh project item-edit --id "$item" --project-id "$project" --field-id "$field" --single-select-option-id "$option" > /dev/null
echo "#$1: $2 is $3"
