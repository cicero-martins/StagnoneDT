#!/bin/bash
# WAV+VEG of the stratified ensemble over 2-10 July 2025, restarted from WAV on 2 July, on simit.
#   The WAV+VEG member of Paper 1 (_veg_waves_ic3d) covers 7-10 July, restarted
#   from WAV (dflowfm_v04AE_nodm_ic3d) on 7 July. This run is the same member
#   restarted from the WAV state of 2 July 00:00 instead, the end of the day of
#   spin-up, so that the canopy acts from the second day on. It keeps the whole
#   configuration of the member (autoTimestep = 3, 8 partitions), whose
#   partitioned grids are those of WAV, since a restart is tied to its
#   partitioning. A stratified cold start with the canopy is not an option under
#   that configuration: it trips maxVelocity = 10 m/s at 01:27 on 1 July, in a
#   cell 478 m deep west of Marettimo, on 8 and on 24 partitions alike.
#   SWAN files of the earlier run (hot_*, com.nc) are left behind, so the wave
#   component starts from its own cold state, as at the restart of 7 July.
#   On completion the output is regridded onto the grids of the WetWise portal.
# Usage, on simit:  nohup bash run_wavveg_ic3d_full_simit.sh > run_wavveg_ic3d_d02.log 2>&1 &
set -uo pipefail
M=$HOME/StagnoneDT/model
SRC=$M/_veg_waves_ic3d
WAV=$M/dflowfm_v04AE_nodm_ic3d
D=/storage/ciceromartinsjr/StagnoneDT/model/_veg_waves_ic3d_d02
PICK=$HOME/simit_tools/simit_pick_cores.sh
BIN=$HOME/Scaricati/delft3dfm/lnx64/bin
PY=$HOME/miniconda3/envs/stagnone_extract/bin/python
N=8
T=8
mountpoint -q /storage || { echo "/storage not mounted"; exit 4; }

if [[ ! -e "$D" ]]; then
    mkdir -p "$D/wave" "$D/diag" "$D/restart_input"
    (cd "$SRC" && find . -maxdepth 1 -type f ! -name 'DFM_interpreted_*' ! -name '*.log' \
        ! -name '*.dia' ! -name '*.bak' ! -name 'status.sh' -exec cp -p {} "$D/" \;)
    (cd "$SRC/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
        ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' -exec cp -p {} "$D/wave/" \;)
    cp -p "$WAV"/DFM_OUTPUT_*/Stagnone_dxy01_15m_000[0-7]_20250702_000000_rst.nc "$D/restart_input/"
    sed -i -E -e 's/20250707_000000_rst/20250702_000000_rst/' \
              -e 's/^(restartDateTime +=) *[0-9]+/\1 20250702000000/' \
              -e 's/^(startDateTime +=) *[0-9]+/\1 20250702000000/' \
              -e 's/^(stopDateTime +=) *[0-9]+/\1 20250710000000/' \
              -e 's/^(tStop +=) *[0-9.]+/\1 691200.0/' "$D"/Stagnone_dxy01_15m*.mdu
    sed -i -E 's#<time>0 3600 [0-9]+</time>#<time>0 3600 691200</time>#' "$D/dimr_config.xml"
fi

bad=$(grep -LE '^startDateTime += *20250702000000' "$D"/Stagnone_dxy01_15m*.mdu
      grep -LE '^stopDateTime += *20250710000000' "$D"/Stagnone_dxy01_15m*.mdu
      grep -LE '^restartFile += *restart_input/.*20250702_000000_rst.nc' "$D"/Stagnone_dxy01_15m*.mdu
      grep -LE '^autoTimestep += *3( |$)' "$D"/Stagnone_dxy01_15m*.mdu
      grep -L '<time>0 3600 691200</time>' "$D/dimr_config.xml")
[[ -z "$bad" ]] || { echo "edit did not apply in: $bad"; exit 3; }
[[ $(ls "$D"/restart_input/*_20250702_000000_rst.nc | wc -l) == "$N" ]] || { echo "restart files missing"; exit 3; }
[[ $(ls "$D"/Stagnone_dxy01_15m_000[0-9]_net.nc | wc -l) == "$N" ]] || { echo "partitioned grids missing"; exit 3; }

until CPUS=$(bash "$PICK" "$N" 1 $$); do sleep 120; done
echo "$(date -Is) start on $CPUS, $N partitions, SWAN threads $T"
t0=$(date +%s)
(
    source /opt/intel/oneapi/setvars.sh > /dev/null 2>&1
    export PATH=$BIN:$PATH
    export OMP_NUM_THREADS=1 I_MPI_WAIT_MODE=1
    export I_MPI_PIN=0 I_MPI_THREAD_YIELD=3 OMP_NUM_THREADS_SWAN=$T
    cd "$D" && taskset -c "$CPUS" run_dimr.sh -c "$N" -m dimr_config.xml
) > "$D/diag/run.log" 2>&1
t1=$(date +%s)
rm -f "$HOME/.simit_cores/$$.claim"
grep -q 'Computation finished' "$D"/DFM_OUTPUT_*/*_0000.dia 2>/dev/null \
    || { echo "$(date -Is) run did not finish, wall $((t1 - t0)) s; see $D/diag/run.log"; exit 5; }
echo "$(date -Is) run finished, wall $((t1 - t0)) s"

"$PY" "$HOME/StagnoneDT/scripts/regrid_wetwise_source.py" --src "$D" \
    --out "$HOME/portal_regrid/_veg_waves_ic3d_d02" > "$D/diag/regrid.log" 2>&1 \
    && echo "$(date -Is) regrid written to ~/portal_regrid/_veg_waves_ic3d_d02" \
    || echo "$(date -Is) regrid failed, see $D/diag/regrid.log"
