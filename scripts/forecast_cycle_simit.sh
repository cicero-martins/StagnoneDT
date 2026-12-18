#!/bin/bash
# One cycle of the daily forecast on simit: set up, run and regrid.
#   The run takes the configuration of WAV+VEG of the stratified ensemble
#   (model/_veg_waves_ic3d, 8 partitions) with the forcing of the cycle,
#   written by build_forecast_forcing.py and copied beforehand into
#   $CYC/forcing. Three changes against that member:
#     autoTimestep = 5, under which the stratified cold start with the canopy
#       runs, and kept in the restarted cycles so that every cycle shares it
#       (its effect on the hindcast was 0.0007 in drifter skill);
#     epsHu = 0.01, maxVelocity = 25 and maxVelocityDiff = 5, the values of
#       the members without waves and of the winter renewal run, which carried
#       rain over 68 days; with epsHu = 1e-4 the IFS rain on the land cells of
#       Marettimo (bed at +10 m) drives films of ~0 m above 10 m/s and aborts
#       the run. Against the cycle of 28 November 2026 without rain, the test
#       with rain and these values leaves the mean water level of the stations
#       within 1 mm and the wave height within 0.4 cm, except +3 cm at
#       AltaVilaEst, the shallowest station;
#     initialFields.ini carries only the [Parameter] blocks of the canopy when
#       the cycle restarts, since an [Initial] block would overwrite the state
#       of the restart; from a cold start it also carries the CMEMS profiles of
#       the forcing over the whole domain, the lagoon included.
#   A restarted cycle takes the restart at its start from the output of an
#   earlier cycle. All cycles use the partitioned grids of the member, so the
#   restarts of one cycle fit the next.
#   STATUS in the cycle directory ends as ok, or as failed with the reason.
#   TPL, when set, names another template with its own partitioned grids, such
#   as _veg_waves_ic3d_noland (net of build_forecast_dryland_net.py); the
#   restarts of one template fit only the cycles of the same template.
#   pavBnd = 0 replaces the 101330 Pa of the template, under which FM adds the
#   inverse barometer to the boundary level. The CMEMS zos already carries the
#   pressure response, and the correction counted it twice: in the test chain
#   of 26 Nov to 6 Dec 2026 (forecast/pav0_<D>) pavBnd = 0 brings the RMSE of
#   the level anomaly at the Altavilla Est gauge from 8.7 to 3.9 cm
#   (validate_forecast_subtidal_2026-11.py). PAVBND sets another value, and
#   PAVBND= (empty) keeps that of the template.
#   SWAN reads FlowBedLevel = 1 and the .dep files of
#   regen_swan_bathy_from_fm.py in ~/StagnoneDT/_stage_swanland, in which the
#   islands are land. The template has FlowBedLevel = 2, under which D-Waves
#   extends the FM bed over the mesh holes and Favignana, Levanzo, Marettimo
#   and the lagoon islands are water (run_wav_wavveg_swanland_simit.sh).
#   SWANLAND=0 keeps the wave inputs of the template.
#   HorizontalMomentumFilter = 1. Over the restart chain a face-scale
#   checkerboard grows on the ring of triangles south and south-west of
#   Marettimo, where the mesh passes from 440-620 m squares to 55 m on the
#   slope (surface speed noise 0.02 m/s on 22 Nov 2026, 0.05 m/s on 16 Dec).
#   Over 7-10 July 2025 the filter lowers that noise from 0.078 to 0.065 m/s,
#   keeps the mean time step (13.3 against 12.7 s) and leaves the drifter
#   skill unchanged (+0.003); anti-creep with it made the run unstable at the
#   northern tip of Marettimo. HMF=0 keeps the filter of the template (off).
#   The boundary offset is uniform, its anchor value at Marettimo on every
#   node (build_bnd_variant_tests.py, variant C). The per-node offset of the
#   template adds MDT(node) - MDT(Marettimo) of the CMEMS mean dynamic
#   topography, a level gradient of 4.6 cm along the boundary on top of zos,
#   which already carries the dynamic topography. The density field of the
#   stratified run does not balance that term, which drives a flow over the
#   whole column. Over 14-18 Dec 2026 the uniform offset brings the depth-mean
#   current over water deeper than 50 m from 0.18 to 0.095 m/s, against
#   0.081 m/s in CMEMS anfc, and raises the mean level in the lagoon by about
#   2 cm. BNDOFFSET=pernode keeps the offset of the template.
# Usage, on simit:
#   bash forecast_cycle_simit.sh <cycle YYYYMMDD> <start YYYY-MM-DD> <stop YYYY-MM-DD> <earlier cycle dir|cold>
set -uo pipefail
CYCLE=$1; S=$2; E=$3; PREV=$4
FC=/storage/ciceromartinsjr/StagnoneDT/forecast
CYC=$FC/$CYCLE
D=$CYC/run
TPL=${TPL:-$HOME/StagnoneDT/model/_veg_waves_ic3d}
IC=$HOME/StagnoneDT/model/dflowfm_v04AE_nodm_ic3d
PICK=$HOME/simit_tools/simit_pick_cores.sh
BIN=$HOME/Scaricati/delft3dfm/lnx64/bin
PY=$HOME/miniconda3/envs/stagnone_extract/bin/python
OLD=20250701to20250710
PAVBND=${PAVBND-0}
HMF=${HMF:-1}
N=8; T=8
fail() { echo "failed: $*" > "$CYC/STATUS"; echo "$(date -Is) failed: $*"; exit 3; }
echo running > "$CYC/STATUS"
mountpoint -q /storage || fail "/storage not mounted"
[[ -s "$CYC/forcing/TAG" ]] || fail "no forcing in $CYC/forcing"
TAG=$(sed -n 1p "$CYC/forcing/TAG" | tr -d '\r')
F0=$(sed -n 2p "$CYC/forcing/TAG" | tr -d '\r')
S8=${S//-/}; E8=${E//-/}
DUR=$(( $(date -ud "$E" +%s) - $(date -ud "$S" +%s) ))

# -- set up --------------------------------------------------------------------
rm -rf "$D"; mkdir -p "$D/wave" "$D/diag" "$D/restart_input"
(cd "$TPL" && find . -maxdepth 1 -type f ! -name '*.cache' ! -name 'DFM_interpreted_*' ! -name '*.dia' \
    ! -name '*.log' ! -name '*.bak' ! -name 'status.sh' ! -name "*$OLD*" ! -name 'nudge_salinity_temperature_*' \
    ! -name 'ic3d_*' ! -name '*CMEMS*.bc' ! -name 'turbid_*.bc' -exec cp -p {} "$D/" \;)
(cd "$TPL/wave" && find . -maxdepth 1 -type f ! -name 'wavm-*' ! -name 'swn-diag*' ! -name '*.log' \
    ! -name 'PET*' ! -name 'hot_*' ! -name '*com*.nc' ! -name 'PRINT*' ! -name '*.bnd' -exec cp -p {} "$D/wave/" \;)
find "$CYC/forcing" -maxdepth 1 -type f ! -name TAG -exec cp -p {} "$D/" \;
cp -p "$CYC"/forcing/wave/*.bnd "$D/wave/"
if [[ ${SWANLAND:-1} != 0 ]]; then
    SL=$HOME/StagnoneDT/_stage_swanland
    cp -p "$SL"/swan_bathy.dep "$SL"/swan_bathy_outer.dep "$D/wave/" || fail "no SWAN .dep in $SL"
    sed -i -E 's/^( *FlowBedLevel *=) *2/\1 1/' "$D/wave/stagnone.mdw"
    [[ $(grep -cE '^ *FlowBedLevel *= *1' "$D/wave/stagnone.mdw") == 2 ]] || fail "FlowBedLevel edit"
fi
# meteo files of build_forecast_forcing.py: met_* (ICON-2I with IFS fallback),
# ifs_* in the cycles built before ICON-2I was introduced
MET=met; [[ -s "$CYC/forcing/met_u10n_$TAG.nc" ]] || MET=ifs
sed -i -e "s/wind_blendedAE_u10n_$OLD\.nc/${MET}_u10n_$TAG.nc/" \
       -e "s/wind_blendedAE_v10n_$OLD\.nc/${MET}_v10n_$TAG.nc/" \
       -e "s/era5_msl_${OLD}_ERA5\.nc/${MET}_msl_$TAG.nc/" \
       -e "s/era5_chnk_${OLD}_ERA5\.nc/${MET}_chnk_$TAG.nc/" \
       -e "s/era5_mer_${OLD}_ERA5\.nc/${MET}_mer_$TAG.nc/" \
       -e "s/nudge_salinity_temperature_2025-07-01_00-00-00\.nc/nudge_salinity_temperature_${F0}_00-00-00.nc/" \
       "$D"/Stagnone_dxy01_15m_new.ext "$D"/Stagnone_dxy01_15m_old.ext
grep -q "$OLD\|2025-07-01" "$D"/Stagnone_dxy01_15m_new.ext "$D"/Stagnone_dxy01_15m_old.ext \
    && fail "old window still referenced in the .ext"

# initial fields: [General], the [Initial] blocks only from a cold start, then the canopy
blocks() {   # $1 file, $2 awk test on the block text
    awk -v want="$2" 'function flush() { if (b != "" && (want == "general" ? b ~ /^\[General\]/ :
                       want == "param" ? b ~ /^\[Parameter\]/ :
                       (b ~ /^\[Initial\]/ && b !~ /dataFile *= *ic3d_lagoon_/))) printf "%s", b; b = "" }
         /^\[/ { flush() } { b = b $0 "\n" } END { flush() }' "$1"
}
{ blocks "$TPL/initialFields.ini" general
  [[ $PREV == cold ]] && blocks "$IC/initialFields.ini" initial
  blocks "$TPL/initialFields.ini" param; } > "$D/initialFields.ini"

for m in "$D"/Stagnone_dxy01_15m*.mdu; do
    sed -i -E -e "s/^(startDateTime +=) *[0-9]+/\1 ${S8}000000/" \
              -e "s/^(stopDateTime +=) *[0-9]+/\1 ${E8}000000/" \
              -e "s/^(tStop +=) *[0-9.]+/\1 ${DUR}.0/" \
              -e 's/^(autoTimestep +=) *[0-9]+/\1 5/' \
              -e 's/^(epsHu +=) *[0-9.eE+-]+/\1 0.01/' \
              -e 's/^(maxVelocity +=) *[0-9.]+/\1 25.0/' \
              -e 's/^(maxVelocityDiff +=) *[0-9.]+/\1 5.0/' "$m"
    [[ -n $PAVBND ]] && sed -i -E "s/^(pavBnd +=) *[0-9.]+/\1 $PAVBND/" "$m"
    [[ $HMF != 0 ]] && sed -i -E 's/^(horizontalMomentumFilter +=) *[0-9]/\1 1/' "$m"
    grep -qiE '^ *comInterval *=' "$m" || sed -i -E 's/^(mapInterval +=.*)$/\1\ncomInterval                       = 3600.0/' "$m"
    p=$(basename "$m" .mdu | sed -n 's/.*_\(00[0-9][0-9]\)$/\1/p')
    if [[ $PREV == cold ]]; then
        sed -i -E -e 's/^(restartFile +=).*/\1/I' -e 's/^(restartDateTime +=).*/\1/I' "$m"
    elif [[ -n $p ]]; then
        sed -i -E -e "s#^(restartFile +=).*#\1 restart_input/Stagnone_dxy01_15m_${p}_${S8}_000000_rst.nc#I" \
                  -e "s/^(restartDateTime +=).*/\1 ${S8}000000/I" "$m"
    fi
done
if [[ ${BNDOFFSET:-uniform} == uniform ]]; then
    "$PY" "$HOME/StagnoneDT/scripts/build_bnd_variant_tests.py" "$D" C > "$D/diag/bndoffset.log" 2>&1 \
        || fail "uniform boundary offset, see $D/diag/bndoffset.log"
fi
sed -i -E "s#<time>0 3600 [0-9]+</time>#<time>0 3600 $DUR</time>#" "$D/dimr_config.xml"
if [[ $PREV != cold ]]; then
    for p in $(seq -f '%04g' 0 $((N - 1))); do
        f=$(ls "$PREV"/run/DFM_OUTPUT_*/Stagnone_dxy01_15m_${p}_${S8}_000000_rst.nc 2>/dev/null | head -1)
        [[ -n $f ]] || fail "no restart of partition $p at $S in $PREV"
        cp -p "$f" "$D/restart_input/"
    done
fi

# every file the .ext and the initial fields name must exist
missing=$(cd "$D" && { grep -hiE '^\s*(forcingFile|locationFile|discharge|FILENAME)\s*=' *_new.ext *_old.ext \
    | sed -E 's/^[^=]*=\s*//; s/\s.*$//'; grep -hE '^\s*dataFile\s*=' initialFields.ini | awk '{print $3}'; } \
    | tr -d '\r' | sort -u | while read -r f; do [[ -f "$f" ]] || echo "$f"; done)
[[ -z "$missing" ]] || fail "missing files: $missing"
bad=$(grep -LE "^startDateTime += *${S8}000000" "$D"/Stagnone_dxy01_15m*.mdu
      grep -LE '^autoTimestep += *5( |$)' "$D"/Stagnone_dxy01_15m*.mdu
      grep -L "<time>0 3600 $DUR</time>" "$D/dimr_config.xml"
      [[ $HMF != 0 ]] && grep -LE '^horizontalMomentumFilter += *1( |$)' "$D"/Stagnone_dxy01_15m*.mdu)
[[ -z "$bad" ]] || fail "edit did not apply in: $bad"
dry=$(grep -hiE '^dryPointsFile *=' "$D"/Stagnone_dxy01_15m*.mdu | sed -E 's/^[^=]*= *//; s/[ #].*$//' | sort -u)
for f in $dry; do [[ -s "$D/$f" ]] || fail "dry-areas file $f missing"; done
for q in stemheight stemdensity stemdiameter; do
    grep -q "quantity *= *$q" "$D/initialFields.ini" || fail "initialFields.ini lacks $q"
done
if [[ $PREV == cold ]]; then
    grep -q 'initialverticalsalinityprofile' "$D/initialFields.ini" || fail "cold start without profiles"
else
    grep -q '^\[Initial\]' "$D/initialFields.ini" && fail "[Initial] block in a restarted cycle"
fi
echo "$(date -Is) cycle $CYCLE set up: $S to $E, from ${PREV##*/}, forcing $TAG"

# -- run -----------------------------------------------------------------------
until CPUS=$(bash "$PICK" "$N" 1 $$); do sleep 120; done
echo "$(date -Is) start on $CPUS"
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
if ! grep -q 'Computation finished' "$D"/DFM_OUTPUT_*/*_0000.dia 2>/dev/null; then
    why=$(grep -m1 -E 'velocity magnitude above threshold|ERROR|forrtl' "$D/diag/run.log" | cut -c1-200)
    fail "run did not finish after $((t1 - t0)) s${why:+: $why}"
fi
echo "$(date -Is) run finished, wall $((t1 - t0)) s"

# -- checks and regrid ------------------------------------------------------------
"$PY" - "$D" <<'PY' >> "$D/diag/checks.log" 2>&1 || fail "checks: $(tail -1 "$D/diag/checks.log")"
import glob, sys
import numpy as np, xarray as xr
d = sys.argv[1]
hw, sa, s1 = [], [], []
# salinity on wet cells only (depth > 0.1 m) and level on wet cells with the
# bed below 0 m: ponds on the land cells of the mesh (bed at +10 m) reach the
# salinity cap of 80 and a level near their bed without any effect on the sea
# or the lagoon
for f in sorted(glob.glob(f'{d}/DFM_OUTPUT_*/*_0*_map.nc')):
    x = xr.open_dataset(f)
    hw.append(float(x['mesh2d_hwav'].std()))
    z = x['mesh2d_s1']
    wet = (z - x['mesh2d_flowelem_bl']) > 0.1
    s = x['mesh2d_sa1']
    if 'mesh2d_nLayers' in s.dims:
        s = s.max('mesh2d_nLayers')
    sa.append(float(s.where(wet).max()))
    s1.append(float(np.abs(z.where(wet & (x['mesh2d_flowelem_bl'] < 0))).max()))
print('hwav std', max(hw), 'sa1 max', max(sa), 's1 max', max(s1))
if max(hw) <= 0: sys.exit('mesh2d_hwav flat: wave coupling inactive')
if max(sa) > 75: sys.exit(f'salinity {max(sa):.1f}: intertidal blowup')
if max(s1) > 5: sys.exit(f'water level {max(s1):.2f} m')
print('checks ok')
PY
"$PY" "$HOME/StagnoneDT/scripts/regrid_wetwise_source.py" --src "$D" --out "$CYC/regrid" \
    > "$D/diag/regrid.log" 2>&1 || fail "regrid, see $D/diag/regrid.log"
echo ok > "$CYC/STATUS"
echo "$(date -Is) cycle $CYCLE ok"
