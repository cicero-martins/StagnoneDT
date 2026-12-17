#!/bin/bash
# WAV and WAV+VEG of the stratified ensemble with the islands present in SWAN, on simit.
#   The members of Paper 1 run D-Waves with FlowBedLevel = 2 ("use and extend"),
#   which extends the FM bed over every SWAN point outside the FM mesh and turns
#   the islands (mesh holes) into water: Favignana, Levanzo and Marettimo in the
#   outer grid, and in the inner grid Isola Lunga, Mozia and Santa Maria, which
#   the inner .dep also lacked. Here both grids read FlowBedLevel = 1 ("use, do
#   not extend") and the .dep files of scripts/regen_swan_bathy_from_fm.py, in
#   which a SWAN point outside every FM face is dry and the rows and columns
#   beyond the open FM boundaries copy the first row or column inside.
#   WAV (dflowfm_v04AE_nodm_ic3d) is rerun over 1-10 July from the stratified
#   start, and WAV+VEG (_veg_waves_ic3d) over 7-10 July from the restart of
#   7 July of that WAV, as in _ic3d_ensemble_simit.sh. Every other input is the
#   member's own. SWAN runs with 8 threads under taskset and I_MPI_PIN = 0.
#   The new .dep files are expected in ~/StagnoneDT/_stage_swanland.
# Usage, on simit:
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh > swanland.log 2>&1 &)
set -uo pipefail
M=$HOME/StagnoneDT/model
D=/storage/ciceromartinsjr/StagnoneDT/model
STAGE=$HOME/StagnoneDT/_stage_swanland
PICK=$HOME/simit_tools/simit_pick_cores.sh
BIN=$HOME/Scaricati/delft3dfm/lnx64/bin
W=$D/dflowfm_v04AE_nodm_ic3d_swanland
V=$D/_veg_waves_ic3d_swanland
N=8
T=8
RST=Stagnone_dxy01_15m_000[0-7]_20250707_000000_rst.nc
mountpoint -q /storage || { echo "/storage not mounted"; exit 4; }
[[ -s $STAGE/swan_bathy.dep && -s $STAGE/swan_bathy_outer.dep ]] || { echo "no .dep in $STAGE"; exit 4; }

copy_inputs() {  # source, destination: inputs, partitioned files and wave inputs, no outputs
    mkdir -p "$2/wave" "$2/diag"
    (cd "$1" && find . -maxdepth 1 -type f ! -name '*.log' ! -name '*.dia' ! -name '*.bak' \
        ! -name 'status.sh' ! -name 'machinefile' -exec cp -p {} "$2/" \;)
    (cd "$1/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
        ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' -exec cp -p {} "$2/wave/" \;)
    cp "$STAGE"/swan_bathy.dep "$STAGE"/swan_bathy_outer.dep "$2/wave/"
    sed -i -E 's/^( *FlowBedLevel *=) *2/\1 1/' "$2/wave/stagnone.mdw"
    [[ $(grep -cE '^ *FlowBedLevel *= *1' "$2/wave/stagnone.mdw") == 2 ]] \
        || { echo "FlowBedLevel edit did not apply in $2"; exit 3; }
    [[ $(ls "$2"/Stagnone_dxy01_15m_000[0-7]_net.nc | wc -l) == "$N" ]] \
        || { echo "partitioned grids missing in $2"; exit 3; }
}

run_case() {  # case directory; blocks until the run ends
    local d=$1 CPUS t0 t1
    until CPUS=$(bash "$PICK" "$N" 1 $$); do sleep 120; done
    echo "$(date -Is) start $d on $CPUS"
    t0=$(date +%s)
    (
        source /opt/intel/oneapi/setvars.sh > /dev/null 2>&1
        export PATH=$BIN:$PATH
        export OMP_NUM_THREADS=1 I_MPI_WAIT_MODE=1
        export I_MPI_PIN=0 I_MPI_THREAD_YIELD=3 OMP_NUM_THREADS_SWAN=$T
        cd "$d" && taskset -c "$CPUS" run_dimr.sh -c "$N" -m dimr_config.xml
    ) > "$d/diag/run.log" 2>&1
    t1=$(date +%s)
    rm -f "$HOME/.simit_cores/$$.claim"
    grep -q 'Computation finished' "$d"/DFM_OUTPUT_*/*_0000.dia 2>/dev/null \
        || { echo "$(date -Is) $d did not finish, wall $((t1 - t0)) s"; return 5; }
    echo "$(date -Is) $d finished, wall $((t1 - t0)) s"
}

[[ -e $W ]] || copy_inputs "$M/dflowfm_v04AE_nodm_ic3d" "$W"
if [[ ! -e $V ]]; then
    copy_inputs "$M/_veg_waves_ic3d" "$V"
    rm -rf "$V/restart_input"; mkdir "$V/restart_input"
fi
echo "$(date -Is) set up $W and $V"

run_case "$W" || exit 5
cp -p "$W"/DFM_OUTPUT_*/$RST "$V/restart_input/"
[[ $(ls "$V"/restart_input/$RST | wc -l) == "$N" ]] || { echo "restart files missing"; exit 3; }
run_case "$V" || exit 5
echo "$(date -Is) both members finished"
