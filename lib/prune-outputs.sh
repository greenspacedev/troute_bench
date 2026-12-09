#!/usr/bin/env bash
# prune-outputs.sh <outputs/troute dir> <hours>: while t-route runs, keep the first output
# file of every <hours>-long period and the newest file; delete the rest (a CONUS season of
# outputs does not fit on disk). t-route still writes every file, so its timing is unchanged.
dir="$1" every=$(( $2 * 3600 ))
touch "${dir}/.pruned"
while sleep 20; do
    files=("${dir}"/troute_output_*.nc)
    last_bucket=""
    for ((i = 0; i < ${#files[@]} - 1; i++)); do   # never the newest: it may be being written
        n="${files[i]##*_}"; n="${n%.nc}"
        t=$(date -u -d "${n:0:8} ${n:8:2}:${n:10:2} UTC" +%s) || continue
        bucket=$(( t / every ))
        if [[ "${bucket}" == "${last_bucket}" ]]; then rm -f "${files[i]}"; else last_bucket="${bucket}"; fi
    done
done
