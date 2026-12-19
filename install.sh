#!/data/data/com.termux/files/usr/bin/bash
# DUNE for Termux. Run with Bash from a checkout, or use the release bundle.
# The release builder replaces the source loader with checked, readable files.
dune_install() (
    set -euo pipefail
    umask 077
    if [[ -z ${PREFIX:-} || ! -x $PREFIX/bin/pkg || ! -x $PREFIX/bin/termux-reload-settings ]]; then
        echo "Please run this installer in Termux on Android." >&2
        exit 1
    fi
    if (( BASH_VERSINFO[0] * 100 + BASH_VERSINFO[1] < 501 )); then
        echo "DUNE needs Bash 5.1 or newer. Update Bash in Termux first." >&2
        exit 1
    fi
    export PATH="$PREFIX/bin:$PATH"
    local stage source_dir
    stage=$(mktemp -d "${TMPDIR:-$PREFIX/tmp}/termux-dune.XXXXXXXX")
    trap 'rm -rf -- "$stage"' EXIT

    # BEGIN LOCAL SOURCE
    if [[ -z ${BASH_SOURCE[0]:-} || ! -f ${BASH_SOURCE[0]:-} ]]; then
        echo 'Use the self-contained install.sh from GitHub Releases.' >&2
        exit 1
    fi
    source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
    if [[ ! -f "$source_dir/src/manage.py" ]]; then
        echo 'Missing src/. Download the standalone installer from GitHub Releases.' >&2
        exit 1
    fi
    cp -- "$source_dir"/src/{manage.py,studio.py,dune.bash} "$stage/"
    # END LOCAL SOURCE

    local -a missing=()
    if ! python3 -ISB -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
        missing+=(python)
    fi
    if [[ ! -f "$PREFIX/share/fonts/TTF/DejaVuSansMono.ttf" ]]; then
        missing+=(ttf-dejavu)
    fi
    if (( ${#missing[@]} > 0 )); then
        printf 'Installing Termux packages: %s\n' "${missing[*]}"
        pkg install -y "${missing[@]}" </dev/null
    fi
    python3 -ISB "$stage/manage.py" install
)

# Run only once Bash has parsed the complete installer.
dune_install
