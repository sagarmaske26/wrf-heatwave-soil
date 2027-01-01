#!/bin/bash
# Download the driving weather: NCEP GDAS/FNL 0.25 degree analyses (NCAR dataset d083003),
# every 6 hours from 12 to 22 July 2022. 41 files, about 19 GB.   Usage: bash scripts/get_fnl.sh <folder>
set -euo pipefail
out=${1:?give an output folder}; mkdir -p "$out"
base=https://osdf-director.osg-htc.org/ncar/gdex/d083003
for h in $(seq 0 6 240); do
  t=$(date -u -d "2022-07-12 00:00 UTC +$h hours" +%Y%m%d%H); f=gdas1.fnl0p25.$t.f00.grib2
  [[ -s $out/$f ]] && { echo "have $f"; continue; }
  curl -sSL --fail --retry 5 --retry-delay 20 -o "$out/$f.part" "$base/${t:0:4}/${t:0:6}/$f"
  [[ $(head -c 4 "$out/$f.part") == GRIB ]] || { echo "$f is not a GRIB file"; exit 1; }
  mv "$out/$f.part" "$out/$f"; echo "got  $f"
done
