#!/bin/sh
# Stop hook: appends Claude's technical narration (design/implementation/proof
# explanations only — no user prompts, no tool/thinking noise) to journal.typ at
# the repo root, converted to Typst via pandoc. Raw and unpolished on purpose —
# meant to be edited and typeset by hand later.
set -eu

REPO_DIR="$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)"
JOURNAL="$REPO_DIR/journal.typ"
STATE_DIR="$REPO_DIR/.claude/hooks/.journal-state"
LOCK="$REPO_DIR/.claude/hooks/.journal.lock"
mkdir -p "$STATE_DIR"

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

# Off-topic noise for a book about ISO 20022 in Rattle: session tooling
# (this hook, the HUD status line, GPG caching, agent-config bookkeeping)
# rather than the message design/implementation/proof/optimization work.
# Best-effort — a regex can't read intent, so some stragglers get through.
DENY='\bhook\b|\btypst\b|\bpandoc\b|backfill|settings\.json|cache TTL|reload the agent|logical commits|agent config docs|pipe-test|retest|gitignore.{0,20}new location|claude-hud|status.?line|sparkline|extra-cmd|sysgraph|birth time|hard.?cap|gpg-agent|passphrase|gnupg|transcript_path|jq scoping|typst-cli|cargo install|\bcargo\b|AGENTS\.md|CLAUDE\.md|continuing to wait|keep waiting|keep polling|wait for this|background.?sleep|moved to background automatically|one action in flight|\.journal-state|inspect the transcript|output quality|blocks survive|eyeball|denylist|regex.{0,15}filter|keyword.?filter'

# One record per line: "<timestamp>\t<base64 markdown text>", so a multi-line
# text block survives the newline-delimited loop below intact.
records=$(tail -n "+$((last + 1))" "$transcript" | jq -r --arg deny "$DENY" '
  select(.type == "assistant")
  | (.timestamp // "") as $ts
  | ((.message.content // []) | map(select(.type == "text") | .text) | join("\n\n")) as $t
  | select($t | length > 0)
  | select($t | test($deny; "i") | not)
  | [$ts, ($t | @base64)] | @tsv
' 2>/dev/null) || records=""

if [ -z "$records" ]; then
  printf '%s\n' "$total" > "$state_file"
  exit 0
fi

typ_batch=""
old_ifs=$IFS
IFS='
'
for line in $records; do
  ts=${line%%	*}
  b64=${line#*	}
  md=$(printf '%s' "$b64" | base64 -d 2>/dev/null) || continue
  typ=$(printf '%s\n' "$md" | pandoc -f gfm -t typst 2>/dev/null) || typ="$md"
  [ -n "$typ" ] || continue
  typ_batch="${typ_batch}// ${ts}
${typ}

"
done
IFS=$old_ifs

[ -n "$typ_batch" ] || { printf '%s\n' "$total" > "$state_file"; exit 0; }

(
  flock -w 5 9 || exit 0
  if [ ! -f "$JOURNAL" ]; then
    {
      echo '// Engineering journal: ISO 20022 in Rattle — design, implementation,'
      echo '// proof and optimization notes, auto-appended by .claude/hooks/journal.sh'
      echo '// on every Stop event. Raw and unpolished by design: reorganize, trim'
      echo '// and typeset freely; nothing here depends on this exact structure.'
      echo '#set page(numbering: "1")'
      echo '#set heading(numbering: "1.1")'
      echo
    } > "$JOURNAL"
  fi
  printf '%s' "$typ_batch" >> "$JOURNAL"
) 9>"$LOCK"

printf '%s\n' "$total" > "$state_file"
