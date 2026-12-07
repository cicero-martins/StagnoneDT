#!/bin/bash
# WAV+VEG of the stratified ensemble over 7-10 July 2025 forced by the ICON-2I wind, on simit.
#   The member of Paper 1 (_veg_waves_ic3d) restarts from WAV on 7 July and is
#   forced by the AE-only blend, in which the wind over the lagoon is the AE
#   station and ERA5 holds outside it. This run is the same member, restart and
#   partitioning included, with the windx and windy blocks of the .ext pointing
#   at the gridded 10 m wind of ICON-2I (download_icon2i_wind_jul2025.py) over
#   the whole domain, so that the drifters of 8-9 July measure what the model
#   wind alone, as in the forecast, does to the surface currents. SWAN takes its
#   wind from FLOW (FlowWind = 2) and follows the same change.
#   The restart state of 7 July was computed with the blend; the lagoon forgets
#   it within hours, a day ahead of the first deployment.
#   SWAN files of the earlier run (hot_*, com.nc) are left behind, as at the
#   restart of the member. FM .cache files are left behind as well.
#   On completion the surface current and the forcing wind are regridded for
#   OpenDrift into data/processed/v04AE_veg_waves_ic3d_icon2i_surface_current.nc.
# Usage, on simit, with the two wind_icon2i_*.nc in ~/StagnoneDT/data/processed:
#   (setsid nohup bash run_wavveg_ic3d_icon2i_simit.sh > run_wavveg_ic3d_icon2i.log 2>&1 &)
set -uo pipefail
M=$HOME/StagnoneDT/model
SRC=$M/_veg_waves_ic3d
WIND=$HOME/StagnoneDT/data/processed
D=/storage/ciceromartinsjr/StagnoneDT/model/_veg_waves_ic3d_icon2i
TAG=v04AE_veg_waves_ic3d_icon2i
PICK=$HOME/simit_tools/simit_pick_cores.sh
BIN=$HOME/Scaricati/delft3dfm/lnx64/bin
PY=$HOME/miniconda3/envs/stagnone_extract/bin/python
N=8
T=8
mountpoint -q /storage || { echo "/storage not mounted"; exit 4; }

if [[ ! -e "$D" ]]; then
    mkdir -p "$D/wave" "$D/diag" "$D/restart_input"
    (cd "$SRC" && find . -maxdepth 1 -type f ! -name 'DFM_interpreted_*' ! -name '*.log' \
        ! -name '*.dia' ! -name '*.bak' ! -name '*.cache' ! -name 'status.sh' \
        ! -name 'wind_blendedAE_*' -exec cp -p {} "$D/" \;)
    (cd "$SRC/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
        ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' -exec cp -p {} "$D/wave/" \;)
    cp -p "$SRC"/restart_input/*_20250707_000000_rst.nc "$D/restart_input/"
    cp -p "$WIND"/wind_icon2i_u10_20250701to20250710.nc "$WIND"/wind_icon2i_v10_20250701to20250710.nc "$D/"
    sed -i -E \
        -e 's|^(forcingFile += *)wind_blendedAE_u10n_20250701to20250710\.nc.*|\1wind_icon2i_u10_20250701to20250710.nc # ICON-2I 10 m wind, Open-Meteo archive|' \
        -e 's|^(forcingFile += *)wind_blendedAE_v10n_20250701to20250710\.nc.*|\1wind_icon2i_v10_20250701to20250710.nc # ICON-2I 10 m wind, Open-Meteo archive|' \
        -e 's|^(forcingVariableName += *)u10n\b|\1u10|' \
        -e 's|^(forcingVariableName += *)v10n\b|\1v10|' \
        "$D/Stagnone_dxy01_15m_new.ext"
fi

E=$D/Stagnone_dxy01_15m_new.ext
bad=""
[[ $(grep -l 'blendedAE\|u10n\|v10n' "$E" | wc -l) == 0 ]] || bad="$bad blend-still-referenced"
[[ $(grep -lE '^forcingFile += *wind_icon2i_u10_' "$E" | wc -l) == 1 ]] || bad="$bad windx-file"
[[ $(grep -lE '^forcingFile += *wind_icon2i_v10_' "$E" | wc -l) == 1 ]] || bad="$bad windy-file"
[[ $(grep -lE '^forcingVariableName += *u10 ' "$E" | wc -l) == 1 ]] || bad="$bad windx-var"
[[ $(grep -lE '^forcingVariableName += *v10 ' "$E" | wc -l) == 1 ]] || bad="$bad windy-var"
[[ -z "$bad" ]] || { echo "edit did not apply:$bad"; exit 3; }
[[ $(ls "$D"/wind_icon2i_?10_20250701to20250710.nc | wc -l) == 2 ]] || { echo "wind files missing"; exit 3; }
[[ $(ls "$D"/restart_input/*_20250707_000000_rst.nc | wc -l) == "$N" ]] || { echo "restart files missing"; exit 3; }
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

"$PY" "$HOME/StagnoneDT/scripts/regrid_member_for_opendrift.py" "$D" "$TAG" > "$D/diag/regrid.log" 2>&1 \
    && echo "$(date -Is) regrid written to ~/StagnoneDT/data/processed/${TAG}_surface_current.nc" \
    || echo "$(date -Is) regrid failed, see $D/diag/regrid.log"
