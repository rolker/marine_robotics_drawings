#!/bin/sh
# Points this clone's git hooks at scripts/hooks. core.hooksPath is shared
# repository configuration, so the main clone and all its worktrees use the
# hook once they carry scripts/hooks. Run once per clone.
set -eu
cd "$(git rev-parse --show-toplevel)"
# The value in effect and the config it comes from ("local", "global", ...).
line=$(git config --show-scope --get core.hooksPath || true)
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
