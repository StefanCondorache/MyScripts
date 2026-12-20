#!/bin/bash

# Copyright (c) 2026 Condorache Ștefan-Eugen
#
# This software is released under the MIT License.

# Editor used for text-like files. Override with SMART_OPEN_EDITOR.
EDITOR_CMD="${SMART_OPEN_EDITOR:-xed}"

# Define standardized output tags
INFO="[INFO]"
ERROR="[ERROR]"

usage() {
    echo "Usage: smart-open [file|directory ...]"
    echo ""
    echo "  no arguments  Opens the current directory in the file manager."
    echo "  directory     Opened with xdg-open (file manager)."
    echo "  text / code   Opened with \$SMART_OPEN_EDITOR (default: xed)."
    echo "  anything else Handed to xdg-open (images, PDFs, video, archives...)."
}

case "$1" in
    -h|--help)
        usage
        exit 0
        ;;
esac

OPEN_CMD=$(command -v xdg-open)
SETSID=$(command -v setsid)
FILE_CMD=$(command -v file)

# Fall back to the standard editor variables if the configured one is missing
if ! command -v "${EDITOR_CMD%% *}" >/dev/null 2>&1; then
    EDITOR_CMD="${VISUAL:-$EDITOR}"
fi
if [ -n "$EDITOR_CMD" ] && ! command -v "${EDITOR_CMD%% *}" >/dev/null 2>&1; then
    EDITOR_CMD=""
fi

STATUS=0

# Launch an app detached from the terminal so it survives closing the shell.
# If it dies right away (no handler for the file type, bad flags...), report
# it instead of failing silently.
launch() {
    local err pid rc state
    err=$(mktemp 2>/dev/null) || err=/dev/null

    $SETSID "$@" </dev/null >/dev/null 2>"$err" &
    pid=$!
    sleep 0.25
    state=$(awk '{print $3}' "/proc/$pid/stat" 2>/dev/null)

    # Still alive: the app opened, leave it running.
    if kill -0 "$pid" 2>/dev/null && [ "$state" != Z ]; then
        [ "$err" != /dev/null ] && rm -f "$err"
        return 0
    fi

    wait "$pid" 2>/dev/null
    rc=$?
    if [ "$rc" -ne 0 ]; then
        echo "$ERROR Failed to launch: $* (exit $rc)" >&2
        [ -s "$err" ] && sed 's/^/        /' "$err" >&2
        rc=1
    else
        rc=0
    fi
    [ "$err" != /dev/null ] && rm -f "$err"
    return $rc
}

open_desktop() {
    if [ -n "$OPEN_CMD" ]; then
        launch "$OPEN_CMD" "$@" || STATUS=1
    else
        echo "$ERROR xdg-open not found; cannot open '$1'." >&2
        STATUS=1
    fi
}

# Decide whether a file belongs in the editor rather than the desktop default.
# Anything `file` can decode as text goes to the editor, so CSV, JSON, YAML,
# XML, logs and source code in any language are covered, not just text/*.
is_text() {
    local target=$1 mime encoding

    if [ -z "$FILE_CMD" ]; then
        # No 'file' command: fall back to well-known text extensions.
        case "${target##*.}" in
            txt|text|md|markdown|log|csv|tsv|json|jsonl|xml|yaml|yml|toml|ini|cfg|conf|sh|bash|zsh|fish|py|rb|pl|php|lua|js|jsx|ts|tsx|css|html|htm|sql|go|rs|c|h|cc|cpp|hpp|java|kt|swift|cs|scala|r|tex|rst|diff|patch|srt|vtt|nfo)
                return 0 ;;
        esac
        return 1
    fi

    mime=$($FILE_CMD --mime-type -b "$target")

    # Empty files have no content to detect; open them in the editor.
    case "$mime" in
        inode/x-empty|application/x-empty) return 0 ;;
    esac

    # Documents meant for a viewer, even if a corner case looks text-like.
    case "$mime" in
        application/pdf|application/epub+zip) return 1 ;;
    esac

    encoding=$($FILE_CMD --mime-encoding -b "$target" 2>/dev/null)
    case "$encoding" in
        binary|""|ERROR*) return 1 ;;
        *) return 0 ;;
    esac
}

# No arguments: open the current directory
if [ $# -eq 0 ]; then
    open_desktop .
    exit $STATUS
fi

for target in "$@"; do
    if [ ! -e "$target" ]; then
        echo "$ERROR '$target' does not exist." >&2
        STATUS=1
        continue
    fi

    if [ -d "$target" ]; then
        open_desktop "$target"
        continue
    fi

    if [ -n "$EDITOR_CMD" ] && is_text "$target"; then
        # Unquoted on purpose so editors with flags (e.g. "code -n") still work
        launch $EDITOR_CMD "$target" || STATUS=1
    else
        open_desktop "$target"
    fi
done

if [ "$STATUS" -ne 0 ]; then
    echo "$INFO Some targets could not be opened." >&2
fi

exit $STATUS
