# Inverse barometer at the open boundary of the daily forecast cycles

Daily forecast cycles of the Stagnone di Marsala model compared with the
Altavilla Est station, 26 November to 5 December 2026, under the boundary
configuration inherited from the v04 hindcasts (`pavBnd = 101330 Pa`) and
under `pavBnd = 0`.

## Forecast cycle and station record

The daily cycle of date D runs D-Flow Flexible Mesh coupled with SWAN on the 15 m mesh
`Stagnone_dxy01_15m` from D−2 to D+2 days, restarted at D−2 from an earlier
cycle. The open boundary level is the sea surface height `zos` of the CMEMS
Mediterranean analysis and forecast (MEDSEA_ANALYSISFORECAST_PHY_006_013,
NEMO 4.2 at 1/24°), interpolated to 49 boundary nodes. The wind and pressure
forcing is the 10 m wind and mean sea level pressure of the ECMWF IFS open
data, and of ICON-2I from the cycle of 8 December. Days [D−1, D) are forced by
the analysis, and days [D, D+1) and [D+1, D+2) are the first and second
forecast day (lead 1 and lead 2).

The station record of Altavilla Est, on the eastern shore of the lagoon, was
provided by C. Nasello (University of Palermo) for 24 November to 6 December
2026. It holds water level at 1 min and wind at 10 min, measured 2 m above
ground, with a second wind record at the Mulino station. Times are converted
from CET to UTC. The gauge has no datum in common with the model, so all
water level comparisons are made on anomalies about the mean over the common
instants. The gauge record is averaged over 10 min, the output interval of the
model.

## Boundary condition with pavBnd = 101330 Pa

With `pavBnd` greater than zero in the MDU, D-Flow FM adds the inverse
barometer correction (pavBnd − p_atm)/(ρ g) to the prescribed boundary level,
where p_atm is the local air pressure of the meteorological forcing. The value
101330 Pa entered the v04 configuration with the ERA5 pressure forcing and was
carried into the forecast template. The correction is consistent only if the
imposed level lacks the static response to air pressure.

The NEMO configuration of the CMEMS Mediterranean system is forced by
atmospheric pressure (Oddo et al., 2014, Geoscientific Model Development 7,
3001), and the system assimilates altimetric sea level anomaly that includes
the dynamic atmospheric correction (Quality Information Document of
MEDSEA_ANALYSISFORECAST_PHY_006_013, issue 2.4). Neither the Quality
Information Document nor the Product User Manual (issue 2.3) states explicitly
whether `zos` carries the pressure response, and the question was settled on
the gauges.

The Marettimo gauge (JRC TAD 658), the reference of the hindcasts, returns
only its fill value in 2026. The offshore reference is therefore the
Pantelleria-Scauri gauge (JRC TAD 660), about 110 km south-west of the lagoon,
where the subtidal level of the Strait of Sicily is coherent with the level
off Marsala. Over the window, in the 25 h running mean:

| Series against the gauge | Pantelleria RMSE (cm) | Pantelleria r | Altavilla Est RMSE (cm) | Altavilla Est r |
|---|---|---|---|---|
| `zos`, mean over the boundary nodes | 2.7 | 0.94 | 2.9 | 0.91 |
| `zos` plus inverse barometer | 4.5 | 0.90 | 6.1 | 0.71 |
| model offshore, pavBnd 101330 | 4.5 | 0.90 | 6.3 | 0.68 |

The model level at the offshore station ObservationPoint01 (bed −343 m)
reproduces `zos` plus the inverse barometer to within 0.7 cm RMS, which
confirms that FM applies the correction. At both gauges `zos` alone is closer
than `zos` with the correction, and a least-squares fit of the Altavilla Est
subtidal level onto `zos` and the inverse barometer gives a negative weight to
the latter (−0.58). The configuration with 101330 Pa therefore counts the
pressure response twice.

## Test chain with pavBnd = 0

Five cycles (28 and 30 November, 2, 4 and 6 December) were rerun on the same
machine with `pavBnd = 0` and otherwise identical input files. The first cycle
restarts on 26 November from the operational cycle of 27 November, when the
air pressure was near 1014 hPa and the inverse barometer near zero, and each
following cycle restarts at D−2 from the previous one. Days [D−2, D) of the
five cycles cover 26 November to 5 December without gaps, and are compared with
the analysis days [D−1, D) of the operational cycles. The lead days are
compared on the dates D of the five test cycles only.

| Comparison | Component | Days | RMSE 101330 (cm) | RMSE 0 (cm) | r 101330 | r 0 | std 101330 (cm) | std 0 (cm) | std gauge (cm) |
|---|---|---|---|---|---|---|---|---|---|
| Altavilla Est, analysis | full | 10.0 | 8.9 | 3.9 | 0.71 | 0.90 | 12.7 | 8.4 | 8.8 |
| Altavilla Est, analysis | subtidal | 9.4 | 7.9 | 2.6 | 0.77 | 0.89 | 11.1 | 5.7 | 5.1 |
| Altavilla Est, analysis | residual | 9.4 | 4.0 | 2.8 | 0.82 | 0.92 | 5.1 | 5.8 | 6.9 |
| Altavilla Est, lead 1 | full | 4.6 | 8.4 | 4.6 | 0.55 | 0.81 | 9.7 | 6.9 | 7.8 |
| Altavilla Est, lead 2 | full | 4.0 | 6.3 | 3.7 | 0.62 | 0.90 | 6.6 | 5.3 | 7.6 |
| offshore vs Pantelleria | subtidal | 9.4 | 4.5 | 2.9 | 0.90 | 0.93 | 8.6 | 2.7 | 5.2 |

Full is the 10 min level, subtidal its 25 h running mean, and residual the
difference of the two (tide and seiche band).

![Water level anomaly and 25 h running mean at Altavilla Est](../outputs/forecast_validation_ae_2026-11/pavbnd_comparison_ae.png)

Without the correction the RMSE of the full level at Altavilla Est falls from
8.9 to 3.9 cm and the correlation rises from 0.71 to 0.90. Most of the gain is
subtidal, where the standard deviation of the model drops from more than twice
that of the gauge (11.1 against 5.1 cm) to 5.7 cm. With 101330 Pa the model
rose about 12 cm above the gauge during the low pressure of 26 to 28 November
and fell up to 7 cm below it during the high pressure of 3 to 5 December
(figure, lower panel), which is the pattern expected of a pressure response
counted twice. The residual band improves as well (RMSE 4.0 to 2.8 cm), since
the subtidal error modulates the water depth over the inlets and with it the
tidal exchange of the lagoon. The forecast days show the same direction of
change on a shorter sample (lead 1, 8.4 to 4.6 cm; lead 2, 6.3 to 3.7 cm).

The wind is not affected by `pavBnd`. Against the Altavilla Est anemometer the
10 m forcing has a mean speed ratio of 1.02 (analysis), 1.02 (lead 1) and 0.98
(lead 2), a correlation of speed of 0.76 to 0.79 and a mean direction
difference of −4° to −8° (`outputs/forecast_validation_ae_2026-11/wind_metrics.csv`).

## Operational configuration

From the cycle of 10 December 2026 the daily cycles run with `pavBnd = 0`,
written into the cycle MDUs by `scripts/forecast_cycle_simit.sh` (the variable
`PAVBND`, empty to keep the template value). A cycle restarts only from a run
with `pavBnd = 0`, since a restart from the earlier configuration carries the
level offset of the double count. The first cycle restarts on 8 December from
the test cycle of 6 December. The hindcast template and the v04 hindcasts keep
101330 Pa.

## Open points

- The hindcasts of July 2025 and the runs of the manuscript on waves and vegetation in the lagoon use 101330 Pa with ERA5
  pressure and the CMEMS reanalysis. In summer the pressure varies less than in
  the window of this comparison, and the size of the effect on those runs has not been
  measured.
- Offshore, `zos` and the model with `pavBnd = 0` have half the subtidal
  standard deviation of the Pantelleria gauge (2.7 against 5.2 cm), while at
  Altavilla Est the model matches the gauge (5.7 against 5.1 cm). The
  amplification of the subtidal signal from the boundary to the lagoon, of
  local origin such as wind set-up, is not separated from a deficit of the
  boundary by this record.
- The anemometer at 2 m and the forcing at 10 m have nearly equal mean speeds.
  A logarithmic profile with a roughness length of 1 mm puts the 10 m wind
  about 20 % above the 2 m wind, so the forcing may be slow by a similar
  fraction, depending on the exposure of the station.
- The forecast days under `pavBnd = 0` rest on four to five days of record.
  The operational cycles from 10 December are the first to be validated with
  the next station record.

## Reproduction

| Step | Script | Output |
|---|---|---|
| station record to UTC csv | `scripts/extract_insitu_2026-11.py` | `data/processed/insitu_2026-11/` |
| operational cycles against the station, by lead | `scripts/validate_forecast_ae_2026-11.py` | `wl_metrics.csv`, `wind_metrics.csv`, `ae_wl_wind_by_lead.png` |
| subtidal level, boundary and gauges, inverse barometer test | `scripts/validate_forecast_subtidal_2026-11.py` | `subtidal_ib_test.csv`, `subtidal_stats.csv`, `subtidal_boundary_ae_pantelleria.png` |
| comparison of the two configurations | `scripts/compare_forecast_pavbnd_ae_2026-11.py` | `pavbnd_comparison.csv`, `pavbnd_comparison_ae.png` |

Outputs are in `outputs/forecast_validation_ae_2026-11/`. The his.nc files of
the cycles are copied from simit to `data/forecast/<cycle>/his/` and
`data/forecast/pav0_<D>/his/`.
