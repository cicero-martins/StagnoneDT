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
#   With the argument swanveg, the script runs WAV+VEG^s instead, the canopy
#   also in SWAN (_morph_sweep_swanveg.py, as _arm_vwf_swan), on the inputs
#   and restart of the WAV+VEG above, which must have finished.
# Usage, on simit:
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh > swanland.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh swanveg > swanland_swanveg.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh f1ac > swanland_f1ac.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh f1acr > swanland_f1acr.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh f1r > swanland_f1r.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh bnd ctl|A|C > swanland_bnd<v>.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh bnd9 R|R0|S3|C > swanland_bnd9<v>.log 2>&1 &)
#   (setsid nohup bash run_wav_wavveg_swanland_simit.sh bnd2d ctl|A > swanland_bnd2d<v>.log 2>&1 &)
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
    local d=$1 CPUS t0 t1 runner=run_dimr.sh fix=$HOME/StagnoneDT/scripts/_swan_vegfix
    # canopy in SWAN: D-Waves omits the iveg selector of the VEGETATION
    # command, and the swan.sh of _swan_vegfix, put ahead on PATH by a copy
    # of run_dimr.sh, inserts iveg = 1 (as in _morph_sweep_simit.sh)
    if grep -qiE '^\s*Vegetation\s*=\s*true' "$d/wave/stagnone.mdw"; then
        sed 's#^export PATH=\$bindir:\$PATH#export PATH='"$fix"':$bindir:$PATH#' \
            "$BIN/run_dimr.sh" > "$fix/run_dimr.sh"
        grep -q "PATH=$fix:" "$fix/run_dimr.sh" || { echo "vegfix runner not built"; return 3; }
        chmod +x "$fix/run_dimr.sh" "$fix/swan.sh"
        runner="$fix/run_dimr.sh --D3D_HOME $BIN/.."
    fi
    until CPUS=$(bash "$PICK" "$N" 1 $$); do sleep 120; done
    echo "$(date -Is) start $d on $CPUS"
    t0=$(date +%s)
    (
        source /opt/intel/oneapi/setvars.sh > /dev/null 2>&1
        export PATH=$BIN:$PATH
        export OMP_NUM_THREADS=1 I_MPI_WAIT_MODE=1
        export I_MPI_PIN=0 I_MPI_THREAD_YIELD=3 OMP_NUM_THREADS_SWAN=$T
        cd "$d" && taskset -c "$CPUS" $runner -c "$N" -m dimr_config.xml
    ) > "$d/diag/run.log" 2>&1
    t1=$(date +%s)
    rm -f "$HOME/.simit_cores/$$.claim"
    grep -q 'Computation finished' "$d"/DFM_OUTPUT_*/*_0000.dia 2>/dev/null \
        || { echo "$(date -Is) $d did not finish, wall $((t1 - t0)) s"; return 5; }
    echo "$(date -Is) $d finished, wall $((t1 - t0)) s"
}

if [[ ${1:-} == f1ac ]]; then
    # WAV with the horizontal momentum filter and anti-creep, the pair that in
    # MaltaDT removed the face-scale checkerboard offshore at a lower cost
    # than the reference; the corrected WAV above must have finished.
    F=$D/dflowfm_v04AE_nodm_ic3d_swanland_f1ac
    grep -q 'Computation finished' "$W"/DFM_OUTPUT_*/*_0000.dia || { echo "WAV not finished"; exit 3; }
    if [[ ! -e $F ]]; then
        mkdir -p "$F/wave" "$F/diag"
        (cd "$W" && find . -maxdepth 1 -type f -exec cp -p {} "$F/" \;)
        (cd "$W/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
            ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' ! -name 'INPUT*' \
            -exec cp -p {} "$F/wave/" \;)
        sed -i -E -e 's/^(antiCreep +=) *0/\1 1/' -e 's/^(horizontalMomentumFilter +=) *0/\1 1/' \
            "$F"/Stagnone_dxy01_15m*.mdu
    fi
    bad=$(grep -LE '^antiCreep += *1' "$F"/Stagnone_dxy01_15m*.mdu
          grep -LE '^horizontalMomentumFilter += *1' "$F"/Stagnone_dxy01_15m*.mdu)
    [[ -z $bad ]] || { echo "edit did not apply in: $bad"; exit 3; }
    echo "$(date -Is) set up $F"
    run_case "$F" || exit 5
    echo "$(date -Is) WAV F1+AC finished"
    exit 0
fi

if [[ ${1:-} == f1acr ]]; then
    # Continuation of the WAV F1+AC above from its restart of 7 July 00:00 to
    # 10 July, the drifter window, after the 9-day run stopped on 7 July 16:22
    # with a velocity of 14 m/s at the northern tip of Marettimo. The SWAN
    # state restarts cold, so the continuation does not repeat the path of the
    # first run exactly.
    F=$D/dflowfm_v04AE_nodm_ic3d_swanland_f1ac
    R=$D/dflowfm_v04AE_nodm_ic3d_swanland_f1ac_r0707
    [[ $(ls "$F"/DFM_OUTPUT_*/$RST | wc -l) == "$N" ]] || { echo "F1+AC restart files missing"; exit 3; }
    if [[ ! -e $R ]]; then
        mkdir -p "$R/wave" "$R/diag" "$R/restart_input"
        (cd "$F" && find . -maxdepth 1 -type f ! -name 'machinefile' -exec cp -p {} "$R/" \;)
        cp -p "$F"/wave/* "$R/wave/" 2>/dev/null
        rm -f "$R"/wave/{wavm-*,swn-diag*,*.log,PET*,hot_*,*com*.nc,PRINT*,INPUT*,NEST*,WNDNOW,Errfile*}
        cp -p "$F"/DFM_OUTPUT_*/$RST "$R/restart_input/"
        for m in "$R"/Stagnone_dxy01_15m_000[0-7].mdu; do
            p=$(basename "$m" .mdu); p=${p##*_}
            sed -i -E -e 's/^(tStop +=) *[0-9.]+/\1 259200.0/' \
                -e 's/^(startDateTime +=) *[0-9]+/\1 20250707000000/' \
                -e "s#^(restartFile +=).*#\\1 restart_input/Stagnone_dxy01_15m_${p}_20250707_000000_rst.nc#" \
                -e 's/^(restartDateTime +=).*/\1 20250707000000/' "$m"
        done
    fi
    for m in "$R"/Stagnone_dxy01_15m_000[0-7].mdu; do
        grep -qE '^tStop += *259200' "$m" && grep -qE '^startDateTime += *20250707000000' "$m" \
            && grep -qE '^restartFile += *restart_input/Stagnone_dxy01_15m_000[0-7]_20250707' "$m" \
            && grep -qE '^antiCreep += *1' "$m" && grep -qE '^horizontalMomentumFilter += *1' "$m" \
            || { echo "continuation edit did not apply in $m"; exit 3; }
    done
    echo "$(date -Is) set up $R"
    run_case "$R" || exit 5
    echo "$(date -Is) WAV F1+AC continuation finished"
    exit 0
fi

if [[ ${1:-} == f1r ]]; then
    # The momentum filter alone over 7-10 July, from the restart of 7 July of
    # the corrected WAV without filter, so that the run also shows how fast the
    # filter removes a checkerboard already present, the case of the daily
    # forecast chain. Inputs are those of the F1+AC continuation, with
    # anti-creep off.
    R=$D/dflowfm_v04AE_nodm_ic3d_swanland_f1ac_r0707
    G=$D/dflowfm_v04AE_nodm_ic3d_swanland_f1_r0707
    [[ $(ls "$W"/DFM_OUTPUT_*/$RST | wc -l) == "$N" ]] || { echo "WAV restart files missing"; exit 3; }
    if [[ ! -e $G ]]; then
        mkdir -p "$G/wave" "$G/diag" "$G/restart_input"
        (cd "$R" && find . -maxdepth 1 -type f ! -name 'machinefile' -exec cp -p {} "$G/" \;)
        (cd "$R/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
            ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' ! -name 'INPUT*' \
            ! -name 'NEST*' ! -name 'WNDNOW' ! -name '*NOW' ! -name 'Errfile*' ! -name 'swaninit' \
            ! -name 'SWANIN*' -exec cp -p {} "$G/wave/" \;)
        cp -p "$W"/DFM_OUTPUT_*/$RST "$G/restart_input/"
        sed -i -E 's/^(antiCreep +=) *1/\1 0/' "$G"/Stagnone_dxy01_15m*.mdu
    fi
    for m in "$G"/Stagnone_dxy01_15m_000[0-7].mdu; do
        grep -qE '^tStop += *259200' "$m" && grep -qE '^startDateTime += *20250707000000' "$m" \
            && grep -qE '^restartFile += *restart_input/Stagnone_dxy01_15m_000[0-7]_20250707' "$m" \
            && grep -qE '^antiCreep += *0' "$m" && grep -qE '^horizontalMomentumFilter += *1' "$m" \
            || { echo "F1 continuation edit did not apply in $m"; exit 3; }
    done
    echo "$(date -Is) set up $G"
    run_case "$G" || exit 5
    echo "$(date -Is) WAV F1 continuation finished"
    exit 0
fi

if [[ ${1:-} == bnd2d ]]; then
    # Depth-averaged serial runs over 1-4 July from the cold start of the
    # corrected WAV, without waves, salinity and temperature: ctl keeps the
    # water level on the whole open boundary, A imposes it on the west only
    # with a Neumann condition on the south and north sides, which D-Flow FM
    # accepts only in a serial run.
    v=${2:?ctl or A}
    B=$D/dflowfm_v04AE_nodm_2d_bnd${v}
    PYENV=$HOME/miniconda3/envs/stagnone_extract/bin/python
    BUILD=$HOME/StagnoneDT/scripts/build_bnd_variant_tests.py
    if [[ ! -e $B ]]; then
        mkdir -p "$B/diag"
        (cd "$W" && find . -maxdepth 1 -type f ! -name 'machinefile' ! -name '*_000[0-9]*' \
            ! -name '*.log' ! -name '*.dia' -exec cp -p {} "$B/" \;)
        "$PYENV" "$BUILD" "$B" 2D || { rm -rf "$B"; exit 3; }
        if [[ $v != ctl ]]; then
            "$PYENV" "$BUILD" "$B" "$v" || { rm -rf "$B"; exit 3; }
        fi
    fi
    grep -qE '^kmx += *0' "$B/Stagnone_dxy01_15m.mdu" && grep -qE '^waveModelNr += *0' "$B/Stagnone_dxy01_15m.mdu" \
        || { echo "2D setup wrong in $B"; exit 3; }
    until CPUS=$(bash "$PICK" 4 1 $$); do sleep 120; done
    echo "$(date -Is) start $B on $CPUS"
    t0=$(date +%s)
    (
        source /opt/intel/oneapi/setvars.sh > /dev/null 2>&1
        export PATH=$BIN:$PATH OMP_NUM_THREADS=4
        cd "$B" && taskset -c "$CPUS" run_dflowfm.sh --autostartstop Stagnone_dxy01_15m.mdu
    ) > "$B/diag/run.log" 2>&1
    rm -f "$HOME/.simit_cores/$$.claim"
    grep -q 'Computation finished' "$B"/DFM_OUTPUT_*/*.dia \
        || { echo "$(date -Is) 2D test $v did not finish, wall $(( $(date +%s) - t0 )) s"; exit 5; }
    echo "$(date -Is) 2D test $v finished, wall $(( $(date +%s) - t0 )) s"
    exit 0
fi

if [[ ${1:-} == bnd9 ]]; then
    # A boundary variant over the 9 days of the corrected WAV, from its cold
    # start, of which the corrected WAV itself is the control. The split of the
    # open boundary into three polylines changes the numbering of the boundary
    # links, and the restart files of 7 July no longer fit ("flowlink
    # mismatches"), so the variants that split the boundary cannot continue
    # from them.
    v=${2:?R, R0, S3 or C}
    B=$D/dflowfm_v04AE_nodm_ic3d_swanland_bnd${v}
    PYENV=$HOME/miniconda3/envs/stagnone_extract/bin/python
    grep -q 'Computation finished' "$W"/DFM_OUTPUT_*/*_0000.dia || { echo "WAV not finished"; exit 3; }
    if [[ ! -e $B ]]; then
        mkdir -p "$B/wave" "$B/diag"
        (cd "$W" && find . -maxdepth 1 -type f ! -name 'machinefile' -exec cp -p {} "$B/" \;)
        (cd "$W/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
            ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' ! -name 'INPUT*' \
            ! -name 'NEST*' ! -name '*NOW' ! -name 'Errfile*' ! -name 'swaninit' \
            ! -name 'SWANIN*' -exec cp -p {} "$B/wave/" \;)
        "$PYENV" "$HOME/StagnoneDT/scripts/build_bnd_variant_tests.py" "$B" "$v" || { rm -rf "$B"; exit 3; }
    fi
    for m in "$B"/Stagnone_dxy01_15m_000[0-7].mdu; do
        grep -qE '^startDateTime += *20250701000000' "$m" && grep -qE '^horizontalMomentumFilter += *0' "$m" \
            && grep -qE '^restartFile += *(#|$)' "$m" \
            || { echo "9-day boundary test setup wrong in $m"; exit 3; }
    done
    echo "$(date -Is) set up $B"
    run_case "$B" || exit 5
    echo "$(date -Is) 9-day boundary test $v finished"
    exit 0
fi

if [[ ${1:-} == bnd ]]; then
    # Open-boundary tests over 7-10 July from the restart of 7 July of the
    # corrected WAV, without the momentum filter: ctl leaves the boundary as
    # it is, A imposes a Neumann condition on the south and north sides and the
    # water level on the west only (serial only, see build_bnd_variant_tests.py),
    # R a Riemann condition on the south and north sides, C makes the offset
    # uniform at the Marettimo anchor. The control separates the tests from
    # the cold start of SWAN that every continuation carries.
    v=${2:?ctl, A, R or C}
    G=$D/dflowfm_v04AE_nodm_ic3d_swanland_f1_r0707
    B=$D/dflowfm_v04AE_nodm_ic3d_swanland_bnd${v}_r0707
    PYENV=$HOME/miniconda3/envs/stagnone_extract/bin/python
    if [[ ! -e $B ]]; then
        mkdir -p "$B/wave" "$B/diag" "$B/restart_input"
        (cd "$G" && find . -maxdepth 1 -type f ! -name 'machinefile' -exec cp -p {} "$B/" \;)
        (cd "$G/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
            ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' ! -name 'INPUT*' \
            ! -name 'NEST*' ! -name '*NOW' ! -name 'Errfile*' ! -name 'swaninit' \
            ! -name 'SWANIN*' -exec cp -p {} "$B/wave/" \;)
        cp -p "$G"/restart_input/$RST "$B/restart_input/"
        sed -i -E 's/^(horizontalMomentumFilter +=) *1/\1 0/' "$B"/Stagnone_dxy01_15m*.mdu
        if [[ $v != ctl ]]; then
            "$PYENV" "$HOME/StagnoneDT/scripts/build_bnd_variant_tests.py" "$B" "$v" || { rm -rf "$B"; exit 3; }
        fi
    fi
    for m in "$B"/Stagnone_dxy01_15m_000[0-7].mdu; do
        grep -qE '^startDateTime += *20250707000000' "$m" && grep -qE '^antiCreep += *0' "$m" \
            && grep -qE '^horizontalMomentumFilter += *0' "$m" \
            && grep -qE '^restartFile += *restart_input/Stagnone_dxy01_15m_000[0-7]_20250707' "$m" \
            || { echo "boundary test edit did not apply in $m"; exit 3; }
    done
    echo "$(date -Is) set up $B"
    run_case "$B" || exit 5
    echo "$(date -Is) boundary test $v finished"
    exit 0
fi

if [[ ${1:-} == swanveg ]]; then
    S=$D/_veg_waves_ic3d_swanland_swanveg
    PYENV=$HOME/miniconda3/envs/stagnone_extract/bin/python
    grep -q 'Computation finished' "$V"/DFM_OUTPUT_*/*_0000.dia || { echo "WAV+VEG not finished"; exit 3; }
    if [[ ! -e $S ]]; then
        mkdir -p "$S/wave" "$S/diag" "$S/restart_input"
        (cd "$V" && find . -maxdepth 1 -type f -exec cp -p {} "$S/" \;)
        (cd "$V/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
            ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' ! -name 'INPUT*' \
            -exec cp -p {} "$S/wave/" \;)
        cp -p "$V"/restart_input/$RST "$S/restart_input/"
        "$PYENV" "$HOME/StagnoneDT/scripts/_morph_sweep_swanveg.py" "$S" || exit 3
    fi
    [[ $(grep -cE '^ *FlowBedLevel *= *1' "$S/wave/stagnone.mdw") == 2 ]] || { echo "FlowBedLevel not 1"; exit 3; }
    grep -q 'Vegetation *= *true' "$S/wave/stagnone.mdw" || { echo "no SWAN canopy"; exit 3; }
    echo "$(date -Is) set up $S"
    run_case "$S" || exit 5
    echo "$(date -Is) WAV+VEG^s finished"
    exit 0
fi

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
