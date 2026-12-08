#!/bin/sh
# Points this clone's git hooks at scripts/hooks. core.hooksPath is shared
# repository configuration, so the main clone and all its worktrees use the
# hook once they carry scripts/hooks. Run once per clone.
set -eu
cd "$(git rev-parse --show-toplevel)"
current=$(git config --get core.hooksPath || true)
if [ -n "$current" ] && [ "$current" != "scripts/hooks" ]; then
    echo "core.hooksPath is already set to '$current'; not changing it." >&2
    echo "Unset it (git config --unset core.hooksPath) or combine the hooks by hand." >&2
    exit 1
fi
git config core.hooksPath scripts/hooks
echo "Installed: core.hooksPath = scripts/hooks"
