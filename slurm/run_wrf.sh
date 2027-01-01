#!/bin/bash
# Run one experiment. The job name chooses the starting soil. Submit from the repository's main folder:
#   sbatch --job-name=CTRL  slurm/run_wrf.sh       normal soil
#   sbatch --job-name=DRY20 slurm/run_wrf.sh       20 % drier
#   sbatch --job-name=WET20 slurm/run_wrf.sh       20 % wetter
# Shorter run:  DAYS=1 sbatch ...      Prepare the folder only:  PREPARE_ONLY=1 SLURM_JOB_NAME=CTRL bash slurm/run_wrf.sh
#SBATCH --job-name=CTRL
#SBATCH --nodes=1
#SBATCH --ntasks=32
#SBATCH --mem-per-cpu=1800M
#SBATCH --time=12:00:00
#SBATCH --output=%x-%j.log
set -euo pipefail
REPO=${SLURM_SUBMIT_DIR:-$PWD}; [[ -n ${PREPARE_ONLY:-} ]] && REPO=$PWD
EXP=${SLURM_JOB_NAME:-CTRL}; DAYS=${DAYS:-10}
source "${PATHS:-$REPO/config/paths.sh}"
case $EXP in
  CTRL)        START=$REAL_DIR/wrfinput_d01 ;;
  DRY20|WET20) START=$SOIL_DIR/wrfinput_$EXP ;;
  *) echo "Job name must be CTRL, DRY20 or WET20"; exit 2 ;;
esac
(( DAYS >= 1 && DAYS <= 10 )) || { echo "DAYS must be 1 to 10"; exit 2; }
[[ -s $START ]] || { echo "Start file not found: $START"; exit 2; }
mkdir -p "$RUNS_DIR"; mkdir "$RUNS_DIR/$EXP"; cd "$RUNS_DIR/$EXP"      # stops if the folder exists

# WRF's lookup tables, then the three files from real.exe. Only wrfinput differs between experiments.
for f in "$WRF_DIR"/run/*; do
  case "${f##*/}" in *.exe|namelist*|wrf*|rsl*|met_em*|README*) ;; *) ln -s "$f" . ;; esac
done
ln -s "$START" wrfinput_d01
ln -s "$REAL_DIR/wrfbdy_d01" "$REAL_DIR/wrflowinp_d01" .
cp "$REPO/config/iofields.txt" .
sed -e "s/run_days = 10,/run_days = $DAYS,/" -e "s/end_day = 22,/end_day = $((12 + DAYS)),/" "$REPO/config/namelist.input" > namelist.input
grep -q "run_days = $DAYS," namelist.input; grep -q "end_day = $((12 + DAYS))," namelist.input
[[ -n ${PREPARE_ONLY:-} ]] && { echo "Prepared $PWD"; exit 0; }

mpirun -np "$SLURM_NTASKS" "$WRF_DIR/main/wrf.exe" > wrf.log 2>&1
grep "SUCCESS COMPLETE WRF" rsl.out.0000
