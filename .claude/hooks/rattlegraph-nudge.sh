#!/bin/sh
# PreToolUse hook: when a search of Rattle/AnTT sources looks like a symbol lookup, remind Claude
# that rattlegraph answers those. It only adds a note; it never blocks or changes the call.
set -u

input=$(cat)
searched=$(printf '%s' "$input" | jq -r '
    if .tool_name == "Grep" then "grep " + ([.tool_input.pattern, .tool_input.path, .tool_input.glob, .tool_input.type] | map(. // "") | join(" "))
    else .tool_input.command // "" end' 2>/dev/null) || exit 0

# One line of the command must be a grep over .rt/.antt files or their directories...
line=$(printf '%s\n' "$searched" |
    grep -E '(^|[;&|(] *)(grep|rg) ' |
    grep -E '\.(rt|antt)([^a-z]|$)|(^|[ /])(src|specs|proofs)(/|[ ]|$)' | head -n 1)
[ -n "$line" ] || exit 0
# ...for something named like a function: `snake_case`, or `fn name`.
printf '%s' "$line" | grep -qE '[a-z]+_[a-z0-9_]+|fn +[a-z]' || exit 0

jq -n '{hookSpecificOutput: {hookEventName: "PreToolUse", additionalContext:
  "This search looks like a symbol lookup in Rattle/AnTT code. For a definition, its source or its callers, use rattlegraph_explore (exact name) or rattlegraph_search (substring); load them with ToolSearch if needed. grep is right for comments, prose and in-body text."}}'
