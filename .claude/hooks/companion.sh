#!/bin/sh
# Stop hook: appends raw tool calls and their results (commands run, files
# written/edited, build/proof output) to journal/companion.log. This is
# the supporting technical detail journal.typ leaves out - kept
# separately, as raw reference material for writing the book later
# (exact commands, diffs, proof verdicts, error messages). Tracked in
# git - only the hook's own bookkeeping (state/lock files) is gitignored.
set -eu

REPO_DIR="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
LOG="$REPO_DIR/journal/companion.log"
STATE_DIR="$REPO_DIR/.claude/hooks/.companion-state"
LOCK="$REPO_DIR/.claude/hooks/.companion.lock"
mkdir -p "$STATE_DIR" "$REPO_DIR/journal"

input=$(cat)
transcript=$(printf '%s' "$input" | jq -r '.transcript_path // empty')
session=$(printf '%s' "$input" | jq -r '.session_id // "unknown"')

[ -n "$transcript" ] && [ -f "$transcript" ] || exit 0

state_file="$STATE_DIR/$session"
last=0
[ -f "$state_file" ] && last=$(cat "$state_file" 2>/dev/null || echo 0)
case "$last" in '' | *[!0-9]*) last=0 ;; esac

total=$(wc -l < "$transcript" | tr -d ' ')
[ "$total" -le "$last" ] && exit 0

CAP=8000

# One record per line: "<timestamp>\t<base64 text>". Tool calls (what was
# run/written) and tool results (what came back), in transcript order.
records=$(tail -n "+$((last + 1))" "$transcript" | jq -r --argjson cap "$CAP" '
  (
    select(.type == "assistant")
    | (.timestamp // "") as $ts
    | (.message.content // [])[]
    | select(.type == "tool_use")
    | (.input | tojson) as $raw
    | ("TOOL_CALL " + .name + "\n" + $raw[0:$cap]
       + (if ($raw | length) > $cap then "\n...[truncated]" else "" end)) as $body
    | [$ts, ($body | @base64)] | @tsv
  ),
  (
    select(.type == "user")
    | (.timestamp // "") as $ts
    | (.message.content) as $c
    | select(($c | type) == "array")
    | $c[]
    | select(.type == "tool_result")
    | (if (.content | type) == "string" then .content else (.content | tostring) end) as $raw
    | ("TOOL_RESULT\n" + $raw[0:$cap]
       + (if ($raw | length) > $cap then "\n...[truncated]" else "" end)) as $body
    | [$ts, ($body | @base64)] | @tsv
  )
' 2>/dev/null) || records=""

if [ -z "$records" ]; then
  printf '%s\n' "$total" > "$state_file"
  exit 0
fi

batch=""
old_ifs=$IFS
IFS='
'
for line in $records; do
  ts=${line%%	*}
  b64=${line#*	}
  body=$(printf '%s' "$b64" | base64 -d 2>/dev/null) || continue
  [ -n "$body" ] || continue
  batch="${batch}=== ${ts} ===
${body}

"
done
IFS=$old_ifs

[ -n "$batch" ] || { printf '%s\n' "$total" > "$state_file"; exit 0; }

(
  flock -w 5 9 || exit 0
  if [ ! -f "$LOG" ]; then
    {
      echo "Companion log: raw tool calls and results from this project's Claude"
      echo "Code sessions, auto-appended by .claude/hooks/companion.sh on every"
      echo "Stop event. Reference material for the book later - exact commands,"
      echo "diffs, build/proof output. Not meant to be read start to finish."
      echo
    } > "$LOG"
  fi
  printf '%s' "$batch" >> "$LOG"
) 9>"$LOCK"

printf '%s\n' "$total" > "$state_file"
