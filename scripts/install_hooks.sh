#!/bin/sh
# Points this clone's git hooks at scripts/hooks. core.hooksPath is shared
# repository configuration, so the main clone and all its worktrees use the
# hook once they carry scripts/hooks. Run once per clone.
set -eu
cd "$(git rev-parse --show-toplevel)"
# The value in effect and the config it comes from ("local", "global", ...).
# Exit 1 means the key is not set; any other failure (git older than 2.26,
# which has no --show-scope, or an unreadable config) stops before a write.
status=0
line=$(git config --show-scope --get core.hooksPath) || status=$?
if [ "$status" -ne 0 ] && [ "$status" -ne 1 ]; then
    echo "Cannot read core.hooksPath (git config exited with $status); nothing changed." >&2
    echo "This script needs git 2.26 or newer and a readable git config." >&2
    exit 1
fi
tab=$(printf '\t')
scope=${line%%"$tab"*}
current=${line#*"$tab"}
if [ -n "$line" ] && [ "$current" != "scripts/hooks" ]; then
    echo "core.hooksPath is already set to '$current' in the $scope git config; not changing it." >&2
    case $scope in
    local | worktree)
        echo "Unset it (git config --$scope --unset core.hooksPath) and run this again," >&2
        echo "or combine the hooks by hand." >&2
        ;;
    global | system)
        echo "That setting applies to all your repositories. A value set in this clone" >&2
        echo "overrides it here, but then the hooks in '$current' no longer run in this" >&2
        echo "clone. To do that, run: git config core.hooksPath scripts/hooks" >&2
        echo "Or combine the hooks by hand." >&2
        ;;
    *)
        echo "It is set on the command line or in the environment (git -c or" >&2
        echo "GIT_CONFIG_*); run this again without it." >&2
        ;;
    esac
    exit 1
fi
git config core.hooksPath scripts/hooks
echo "Installed: core.hooksPath = scripts/hooks"
