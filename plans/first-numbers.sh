#!/usr/bin/env bash
# =============================================================================
# plans/first-numbers.sh: the first reportable t-route numbers on the benchmark VM.
#
#   plans/first-numbers.sh [STAGE ...]     default: every stage, in order
#
# Stages (each one is skipped once done; markers and a log in results/.plan/):
#   preflight  host label set, AVX2, nothing else heavy running, USGS key, clean checkout
#   build      ./build.sh baseline-long
#   noise      ana-1d, 3 repeats: run-to-run noise on this host
#   30d        ana-30d and retro-30d, 3 repeats each
#   year       retro-wy2022 then ana-wy2022, 1 repeat each (~420 + ~125 GB of forcing)
#   cores      (only when named) core scaling: t-route alone on frozen retro-30d inputs,
#              cpu_pool 1 2 4 8 16 24, 3 repeats each (CPU_POOLS=... to change)
#
# Every run uses CACHE=shared: forcing is prefetched once, in parallel, untimed
# (./bench.sh prefetch), so preprocess is timed without the download. A stage stops the plan
# when a batch has a failed run or a failed health check (including the comparison with the
# NWM flow); fix it and rerun the plan, which resumes at that stage.
#
# Options: FORCE=1 (run even if the host looks busy), YEAR_ORDER="retro ana",
#          HEADROOM_GB=50 (free space kept on top of the forcing a stage needs).
# Run it detached, e.g.  nohup plans/first-numbers.sh >results/.plan/nohup.out 2>&1 &
# Copy results off the VM while it runs (vm-setup/pull-results.sh on the laptop, hourly).
# =============================================================================
set -euo pipefail

BENCH="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${BENCH}"
STATE="${BENCH}/results/.plan"
mkdir -p "${STATE}"
LOG="${STATE}/plan.log"
V=baseline-long
HEADROOM_GB="${HEADROOM_GB:-50}"
YEAR_ORDER="${YEAR_ORDER:-retro ana}"

log() { printf '%(%Y-%m-%d %H:%M:%S)T %s\n' -1 "$*" | tee -a "${LOG}"; }
die() { log "STOP: $*"; exit 1; }
done_mark() { touch "${STATE}/$1.done"; log "stage $1 done"; }
is_done() { [[ -f "${STATE}/$1.done" ]]; }

free_gb() { df -Pk "${BENCH}" | awk 'NR==2 {printf "%d", $4/1048576}'; }

# newest batch whose name ends with _<tag>
batch_for() { ls -1d "${BENCH}/results/"*_"$1" 2>/dev/null | sort | tail -1; }

# gate: no failed run, no failed health check in the batch
gate() {
    local b="$1"
    [[ -d "${b}" ]] || die "no batch for $2"
    python3 - "${b}" <<'PY' || die "batch $(basename "$1") failed its checks; see its summary.md"
import csv, json, sys
from pathlib import Path
b = Path(sys.argv[1])
rows = [r for r in csv.DictReader(open(b / "runs.csv")) if r["warmup"] == "0" and r["step"] != "prepare"]
bad = [r for r in rows if r["exit_code"] != "0" or r["oom_killed"] == "True"]
fails = []
for f in b.glob("runs/*/*/r*/health.json"):
    fails += [f"{f.parent.name}: {c['check']}: {c['note']}" for c in json.loads(f.read_text()) if c["status"] == "fail"]
if not list(b.glob("runs/*/*/r*/health.json")):
    fails.append("no health checks ran")
for r in bad:
    print(f"failed run: {r['variant']} r{r['repeat']} {r['step']} exit {r['exit_code']}")
for x in fails:
    print(f"health fail: {x}")
sys.exit(1 if bad or fails else 0)
PY
    log "gate passed: $(basename "${b}")"
}

# run_case <case> <tag> <repeats> <extra env...>
run_case() {
    local case="$1" tag="$2" reps="$3"; shift 3
    log "prefetch ${case}"
    ./bench.sh prefetch "${case}" "${V}" 2>&1 | tee -a "${LOG}"
    log "run ${case} (${tag}), ${reps} repeat(s)"
    env CACHE=shared REPEATS="${reps}" STEPS="preprocess troute" KEEP=first TAG="${tag}" TB_INHIBITED=none "$@" \
        ./bench.sh run "${case}" "${V}" 2>&1 | tee -a "${LOG}"
    gate "$(batch_for "${tag}")" "${tag}"
}

stage_preflight() {
    [[ -f .env ]] || die "no .env (USGS key, HOST_TAG)"
    # shellcheck disable=SC1091
    set -a; source .env; set +a
    [[ -n "${HOST_TAG:-}" ]] || die "set HOST_TAG in .env (H2 on the benchmark VM)"
    [[ -n "${HYDROTOOLS_USGS_API_KEY:-}" ]] || die "no HYDROTOOLS_USGS_API_KEY in .env"
    grep -qw avx2 /proc/cpuinfo || die "no AVX2: the VM is on the generic CPU type again (ask for 'host')"
    [[ -z "$(git status --porcelain --untracked-files=no)" ]] || die "uncommitted changes in the checkout"
    git fetch -q origin && [[ -n "$(git branch -r --contains HEAD)" ]] || die "HEAD $(git rev-parse --short HEAD) is not pushed"
    if [[ "${FORCE:-0}" != 1 ]]; then
        local others load
        others=$(docker ps -q | wc -l)
        load=$(awk '{print int($1)}' /proc/loadavg)
        (( others == 0 )) || die "${others} container(s) running; pause other work (FORCE=1 to override)"
        (( load < 2 )) || die "load average ${load}; pause other work (FORCE=1 to override)"
    fi
    log "host $(hostname) ${HOST_TAG}; $(nproc) CPUs; $(free_gb) GB free; checkout $(git rev-parse --short HEAD)"
    done_mark preflight
}

stage_build() { ./build.sh "${V}" 2>&1 | tee -a "${LOG}"; done_mark build; }
stage_noise() { run_case 03w_ana_1d x01 3; done_mark noise; }
stage_30d() { run_case 03w_ana_30d x11 3; run_case 03w_retro_30d x12 3; done_mark 30d; }

stage_cores() {
    run_case 03w_retro_30d x21 3 INPUTS="${V}" STEPS=troute CPU_POOLS="${CPU_POOLS:-1 2 4 8 16 24}"
    done_mark cores
}

stage_year() {
    local mode case tag need
    for mode in ${YEAR_ORDER}; do
        case "${mode}" in
            retro) case=03w_retro_wy2022 tag=x14 need=420 ;;
            ana) case=03w_ana_wy2022 tag=x13 need=125 ;;
            *) die "YEAR_ORDER: unknown mode ${mode}" ;;
        esac
        is_done "year-${mode}" && continue
        local have; have=$(free_gb)
        # space already taken by a partial prefetch counts as available
        (( have + 0 >= need + HEADROOM_GB )) || [[ -f "${STATE}/prefetch-${mode}.started" ]] \
            || die "${case} needs ~${need} GB of forcing + ${HEADROOM_GB} GB headroom; ${have} GB free"
        touch "${STATE}/prefetch-${mode}.started"
        run_case "${case}" "${tag}" 1 WARMUP=0
        done_mark "year-${mode}"
    done
    done_mark year
}

STAGES=("$@")
[[ ${#STAGES[@]} -gt 0 ]] || STAGES=(preflight build noise 30d year)
log "plan: ${STAGES[*]} (from $(git rev-parse --short HEAD))"
for s in "${STAGES[@]}"; do
    declare -F "stage_${s}" >/dev/null || die "unknown stage ${s}"
    if is_done "${s}"; then log "stage ${s}: already done"; continue; fi
    log "stage ${s}"
    "stage_${s}"
done
log "plan finished. Batches:"
ls -1d results/*_x[0-9]* 2>/dev/null | tee -a "${LOG}"
