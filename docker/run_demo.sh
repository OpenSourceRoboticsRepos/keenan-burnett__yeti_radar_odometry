#!/bin/bash
# Paper Table II demo: radar metric localization (forward vs. reverse traversal) on
# the public Boreas sequence 2020-11-26-13-58 with rigid, motion-compensated and
# motion+Doppler-compensated RANSAC. Env: DATA_DIR (download/output root, default
# a temporary directory), MAX_PAIRS (0 = all 428 pairs).
set -euo pipefail
DATA_DIR="${DATA_DIR:-$(mktemp -d)}"
MAX_PAIRS="${MAX_PAIRS:-0}"
ROOT="${DATA_DIR}/boreas-2020-11-26-13-58"
OUT="${DATA_DIR}/results"
mkdir -p "${ROOT}" "${OUT}"

echo "[demo] downloading public Boreas data to ${ROOT} (max pairs: ${MAX_PAIRS})"
python3 -I /yeti/docker/fetch_boreas_loc.py --out "${ROOT}" --max-pairs "${MAX_PAIRS}"

echo "[demo] running yeti localization"
cd "${OUT}"
start=$(date +%s)
/yeti/build/localization --root "${ROOT}" > localization.log
echo "[demo] localization finished in $(( $(date +%s) - start )) s; last pair:"
tail -n 6 localization.log

python3 -I /yeti/docker/evaluate_localization.py \
    "${OUT}/localization_accuracy.csv" "${ROOT}/applanix/radar_loc_gt.csv"
