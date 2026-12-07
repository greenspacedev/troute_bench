#!/usr/bin/env bash
# conus-preprocess.sh: run the variant's own preprocess_data.sh for the whole of CONUS
# (VPU=CONUS). The pipeline only knows single VPUs, so three things change, nothing else:
# CONUS is accepted, and no mask is given to makedf or to t-route.
set -euo pipefail
cd /routing-comparison-nwm-nextgen-troute
S=scripts/bash/preprocess_data.sh T=data/troute_template.yaml
for want in '^VALID_VPUS="' '^ *--mask ' ; do
    grep -q -- "${want}" "${S}" || { echo "conus-preprocess: '${want}' not found in ${S}" >&2; exit 1; }
done
grep -q 'mask_file_path:' "${T}" || { echo "conus-preprocess: no mask_file_path in ${T}" >&2; exit 1; }
sed -i -e 's/^VALID_VPUS="/VALID_VPUS="CONUS /' -e '/^ *--mask /d' "${S}"
sed -i '/mask_file_path:/d' "${T}"
touch data/vpuconus_ids.txt   # the script moves a mask file into domain/; nothing reads it
exec bash "${S}" --START_TIME "${START_TIME}" --FORECAST_TYPE "${FORECAST_TYPE}" --VPU CONUS --N_CPUS "${N_CPUS}"
