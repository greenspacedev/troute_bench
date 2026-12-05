#!/usr/bin/env bash
# wget-cache.sh: a stand-in for wget inside the preprocess container (CACHE=shared).
#
# bench.sh mounts it at /usr/local/bin/wget, ahead of the image's own wget, and mounts the
# shared forcing cache (data/forcing-cache) at /forcing-cache. Every file the pipeline asks
# for is looked up by URL (/forcing-cache/<host>/<path>): a hit becomes a symlink at the
# requested place, a miss is downloaded into the cache first. The pipeline's code is not
# changed; only its downloads are. The t-route container mounts the cache at the same path
# (read-only), so the symlinks resolve there too.
#
# Handles the forms the pipeline uses:
#   wget [-nv|-q] -O FILE URL        wget [-nv|-q] -O FILE -i LIST (one URL)
#   wget [-nv|-q] -P DIR -i LIST     wget [-nv|-q] -P DIR URL ...
# Anything else goes to the real wget unchanged.
set -uo pipefail

CACHE="${FORCING_CACHE_DIR:-/forcing-cache}"
self="$(readlink -f "$0")"
REAL=""
for w in $(type -ap wget); do
    [[ "$(readlink -f "${w}")" == "${self}" ]] || { REAL="${w}"; break; }
done
[[ -n "${REAL}" ]] || { echo "wget-cache: no real wget found" >&2; exit 127; }

out="" dir="" list="" urls=() passthru=0
args=("$@")
while [[ $# -gt 0 ]]; do
    case "$1" in
        -nv|-q|--no-verbose|--quiet) shift ;;
        -O) out="$2"; shift 2 ;;
        -P) dir="$2"; shift 2 ;;
        -i) list="$2"; shift 2 ;;
        -*) passthru=1; break ;;
        *) urls+=("$1"); shift ;;
    esac
done
if [[ -n "${list}" ]]; then
    while read -r u _; do [[ -n "${u}" ]] && urls+=("${u}"); done < "${list}"
fi
if [[ "${passthru}" == 1 || ${#urls[@]} -eq 0 || ( -n "${out}" && ${#urls[@]} -ne 1 ) || ( -n "${out}" && -n "${dir}" ) ]]; then
    exec "${REAL}" "${args[@]}"
fi

key() { local k="${1#*://}"; echo "${CACHE}/${k%%\?*}"; }

fetch() {  # fetch URL -> cache path (downloads on a miss)
    local p; p="$(key "$1")"
    if [[ ! -s "${p}" ]]; then
        mkdir -p "$(dirname "${p}")"
        "${REAL}" -nv -O "${p}.part.$$" "$1" || { rm -f "${p}.part.$$"; return 1; }
        mv -f "${p}.part.$$" "${p}"
        echo "wget-cache: miss ${1}" >&2
    fi
    echo "${p}"
}

rc=0 hits=0
for u in "${urls[@]}"; do
    if [[ -n "${out}" ]]; then
        target="${out}"
    else
        target="${dir:-.}/$(basename "${u%%\?*}")"
        mkdir -p "${dir:-.}"
    fi
    p="$(fetch "${u}")" || { echo "wget-cache: failed ${u}" >&2; rc=8; continue; }
    ln -sfn "${p}" "${target}"
    hits=$((hits + 1))
done
echo "wget-cache: ${hits} of ${#urls[@]} file(s) linked from ${CACHE}" >&2
exit "${rc}"
