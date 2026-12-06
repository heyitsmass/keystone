#!/usr/bin/env bash
# Install keystone into OpenCode (Linux, macOS). Needs python3 >= 3.10, curl or wget, and tar.
#
#   curl -fsSL https://keystone.heyitsmass.dev/install | bash
#   curl -fsSL https://keystone.heyitsmass.dev/install | bash -s -- --project ~/my-app
#   curl -fsSL https://keystone.heyitsmass.dev/install | bash -s -- --uninstall
#
# Downloads the repo tarball into a temp dir, runs opencode/install.py from it with your
# arguments, and deletes the temp dir. The installed files don't depend on the download.
#
# Environment:
#   KEYSTONE_REF=<branch|tag|commit>  what to install (default: main)
#   KEYSTONE_SOURCE=<dir>             use this local checkout instead of downloading
#
# Everything is inside main(), called on the last line, so a truncated download runs nothing.

set -euo pipefail

KEYSTONE_TMP=""

cleanup() {
    if [ -n "$KEYSTONE_TMP" ]; then
        rm -rf "$KEYSTONE_TMP"
    fi
}

main() {
    local repo="heyitsmass/keystone"
    local ref="${KEYSTONE_REF:-main}"

    local bold="" red="" green="" yellow="" reset=""
    if [ -t 1 ]; then
        bold=$'\033[1m' red=$'\033[31m' green=$'\033[32m' yellow=$'\033[33m' reset=$'\033[0m'
    fi
    say() { printf '%s\n' "$*"; }
    step() { printf '%s==>%s %s\n' "$bold" "$reset" "$*"; }
    fail() { printf '%serror:%s %s\n' "$red" "$reset" "$*" >&2; exit 1; }

    local arg uninstall=0 dry=0
    for arg in "$@"; do
        case "$arg" in
            -h|--help)
                cat <<EOF
Install keystone into OpenCode.

Usage:
  curl -fsSL https://keystone.heyitsmass.dev/install | bash [-s -- OPTIONS]
  bash install.sh [OPTIONS]

Options (passed to opencode/install.py):
  --project DIR   install into DIR/.opencode instead of ~/.config/opencode
                  (\$XDG_CONFIG_HOME/opencode if set)
  --uninstall     remove what a previous install put there (add the same --project)
  --dry-run       print the actions without changing anything
  --force         overwrite same-named skills/commands that keystone didn't install
  --opencode-version 1|2
                  install the plugins for OpenCode 1.x or 2.x (default: what
                  \`opencode --version\` says, or 2 when opencode isn't on PATH)
  -h, --help      show this help

Environment:
  KEYSTONE_REF=<branch|tag|commit>  version to install (default: main)
  KEYSTONE_SOURCE=<dir>             use a local checkout instead of downloading

Re-run the same command to update in place, also after upgrading OpenCode.
EOF
                return 0
                ;;
            --uninstall) uninstall=1 ;;
            --dry-run) dry=1 ;;
        esac
    done

    # Python 3.10+: python3, or python if that one is new enough.
    local py="" cand ver found=""
    for cand in python3 python; do
        command -v "$cand" >/dev/null 2>&1 || continue
        ver="$("$cand" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null </dev/null || true)"
        case "$ver" in
            3.[0-9]) found="${found:-$cand $ver}" ;;
            3.[0-9][0-9]*) py="$cand"; break ;;
            *) found="${found:-$cand ${ver:-(unusable)}}" ;;
        esac
    done
    if [ -z "$py" ]; then
        if [ -n "$found" ]; then
            printf '%serror:%s keystone needs Python 3.10 or newer; found %s.\n' "$red" "$reset" "$found" >&2
        else
            printf '%serror:%s keystone needs Python 3.10 or newer; python3 was not found.\n' "$red" "$reset" >&2
        fi
        local hint=""
        if [ "$(uname -s)" = "Darwin" ]; then
            hint="brew install python"
        elif command -v apt-get >/dev/null 2>&1; then
            hint="sudo apt-get install python3"
        elif command -v dnf >/dev/null 2>&1; then
            hint="sudo dnf install python3"
        elif command -v pacman >/dev/null 2>&1; then
            hint="sudo pacman -S python"
        elif command -v zypper >/dev/null 2>&1; then
            hint="sudo zypper install python311"
        elif command -v apk >/dev/null 2>&1; then
            hint="sudo apk add python3"
        fi
        if [ -n "$hint" ]; then
            say "Install it with:  $hint" >&2
        fi
        say "If your distribution's python3 is older than 3.10, install a newer one (e.g. with uv or pyenv) and put it first on PATH as python3." >&2
        exit 1
    fi

    local src
    if [ -n "${KEYSTONE_SOURCE:-}" ]; then
        src="$KEYSTONE_SOURCE"
        [ -f "$src/opencode/install.py" ] || fail "KEYSTONE_SOURCE=$src has no opencode/install.py"
        step "Using local checkout $src"
    else
        command -v tar >/dev/null 2>&1 || fail "tar is required"
        local base="${KEYSTONE_TARBALL_BASE:-https://codeload.github.com/$repo/tar.gz}"
        local url="$base/$ref"
        KEYSTONE_TMP="$(mktemp -d "${TMPDIR:-/tmp}/keystone.XXXXXX")"
        trap cleanup EXIT
        trap 'exit 130' INT
        trap 'exit 143' TERM
        local tarball="$KEYSTONE_TMP/keystone.tar.gz"
        step "Downloading keystone ($ref)"
        if command -v curl >/dev/null 2>&1; then
            curl -fsSL --retry 3 -o "$tarball" "$url" </dev/null || fail "download failed: $url"
        elif command -v wget >/dev/null 2>&1; then
            wget -q -O "$tarball" "$url" </dev/null || fail "download failed: $url"
        else
            fail "curl or wget is required"
        fi
        mkdir "$KEYSTONE_TMP/src"
        tar -xzf "$tarball" -C "$KEYSTONE_TMP/src" --strip-components=1 || fail "could not unpack $url"
        src="$KEYSTONE_TMP/src"
        [ -f "$src/opencode/install.py" ] || fail "$ref has no opencode/install.py"
    fi

    if [ "$uninstall" = 1 ]; then
        step "Uninstalling keystone from OpenCode"
    else
        step "Installing keystone into OpenCode with $py"
    fi
    local status=0
    "$py" "$src/opencode/install.py" "$@" </dev/null || status=$?
    [ "$status" = 0 ] || exit "$status"

    if [ "$uninstall" = 0 ] && [ "$dry" = 0 ]; then
        say "${green}Done.${reset} Re-run the same command to update."
        if ! command -v opencode >/dev/null 2>&1; then
            say "${yellow}note:${reset} opencode is not on PATH; install it with:  curl -fsSL https://opencode.ai/v2/install | bash"
        fi
    fi
}

main "$@"
