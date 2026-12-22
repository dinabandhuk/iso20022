#!/bin/sh
# SessionStart hook: confirms the rattlegraph MCP server's binary is in
# place before the session relies on it. Never blocks the session (always
# exits 0) - this is a one-line readiness note, not a build step; rebuilding
# can take tens of minutes on a cold disk cache and has no place in
# session startup.
set -u

BIN="/home/spectra/repos/rattlegraph/bazel-bin/rattlegraph"

if [ -x "$BIN" ]; then
    echo "rattlegraph MCP server is built. To find a Rattle/AnTT definition, its source or its callers, call rattlegraph_explore (exact name) or rattlegraph_search (substring) first; use grep for prose, reference/ and in-body text."
else
    echo "rattlegraph binary not found at $BIN - run 'scripts/install.sh' in /home/spectra/repos/rattlegraph to build and register it before relying on the rattlegraph MCP tools."
fi

exit 0
