# Validation of the daily forecast cycles against the Altavilla Est station, 26 November to 5 December 2026

The Stagnone di Marsala model (D-Flow FM coupled with SWAN) has run a daily
forecast cycle since 27 November 2026. Each cycle of date D covers D−2 to D+2
days, with the open boundary level taken from the sea surface height `zos` of
the CMEMS Mediterranean analysis and forecast
(MEDSEA_ANALYSISFORECAST_PHY_006_013) and the wind and air pressure from the
ECMWF IFS (ICON-2I from 8 December).

C. Nasello (University of Palermo) provided the record of the Altavilla Est
station, on the eastern shore of the lagoon, for 24 November to 6 December
2026: water level every minute, and wind every 10 minutes at 3 m above ground
at Altavilla Est and at Mulino. The cycles are compared with this record over
26 November to 5 December. The gauge has no datum in common with the model, so
water levels are compared as anomalies about the mean of each series.

## Wind

The 10 m wind forcing at Altavilla Est has a mean speed within 2 % of the
station anemometer at 3 m, a correlation of speed of 0.76 and a mean direction
difference of −4° on the analysis days. The first and second forecast days give
the same values to within 0.03 in correlation and 5° in direction. Reduced to
10 m with the logarithmic profile of the July 2025 hindcasts (roughness length
1 mm, factor 1.15), the station wind exceeds the forcing by about 13 %, a
deficit of the same sign as that of ERA5 against the lagoon stations in July
2025 (−1.0 m/s).

## Water level of the operational cycles

The operational cycles reproduce the timing of the tidal and wind-driven
oscillations at Altavilla Est, with a correlation of 0.71 and an RMSE of
8.9 cm. Most of that error lies in the slow component of the level (25 h
running mean), whose standard deviation in the model is 11.1 cm against 5.1 cm
at the gauge. The model stands about 12 cm above the gauge during the low
pressure of 26 to 28 November and up to 7 cm below it during the high pressure
of 3 to 5 December.

![Water level anomaly and 25 h mean at Altavilla Est](../outputs/forecast_validation_ae_2026-11/pavbnd_fig1_series.png)

The orange line is the operational cycles, and the blue line the same cycles
rerun with the boundary setting corrected as described below.

## Source of the discrepancy

The cycles inherited `pavBnd = 101330 Pa` from the configuration of the July
2025 hindcasts. With this setting D-Flow FM adds to the boundary level the
inverse barometer, (pavBnd − p_atm)/(ρ g), about 1 cm of rise per hPa of
pressure below 1013 hPa. The Mediterranean ocean model behind `zos` is itself
forced by air pressure (Oddo et al., 2014, Geoscientific Model Development 7,
3001), so `zos` already carries this response and the boundary received it
twice.

![Subtidal model error against the inverse barometer](../outputs/forecast_validation_ae_2026-11/pavbnd_fig2_mechanism.png)

The slow component of the model error at Altavilla Est follows the inverse
barometer with a slope of 1.25, close to the slope of 1 of a response counted
twice. Offshore, the Pantelleria-Scauri gauge (JRC TAD 660, about 110 km
south-west of the lagoon) is closer to `zos` alone (RMSE 2.7 cm) than to `zos`
with the inverse barometer (4.5 cm).

## Cycles rerun with pavBnd = 0

The cycles of 28 November to 6 December were rerun with `pavBnd = 0`, which
leaves `zos` alone at the boundary, with the same mesh, forcing files and
initial state as the operational cycles. The slope of the error against the
inverse barometer falls from 1.25 to 0.22 (blue line in the figure above).

![RMSE against the gauge, operational and rerun cycles](../outputs/forecast_validation_ae_2026-11/pavbnd_fig3_rmse.png)

| Altavilla Est, analysis days | Operational (101330 Pa) | Rerun (0) |
|---|---|---|
| RMSE, full level | 8.9 cm | 3.9 cm |
| correlation, full level | 0.71 | 0.90 |
| standard deviation of the 25 h mean (gauge 5.1 cm) | 11.1 cm | 5.7 cm |

The rerun cycles follow the gauge through both pressure events, and the error
falls in every component and on both forecast days. The tidal and seiche band
improves as well (4.0 to 2.8 cm), since the slow level sets the water depth
over the inlets and with it the tidal exchange. The forecast days rest on four
to five days of record.

## Operational configuration

- The daily cycles run with `pavBnd = 0` from the cycle of 10 December 2026,
  restarted only from runs under the same setting.
- The July 2025 hindcasts, including the runs of the manuscript on waves and
  vegetation in the lagoon, keep 101330 Pa.

## Open points

- In the July 2025 hindcasts the pressure ranged from 1009 to 1019 hPa and the
  inverse barometer had a subtidal standard deviation of 2.4 cm, against
  6.0 cm in this window. At the Marettimo gauge `zos` alone gives an RMSE of
  1.2 cm and `zos` with the inverse barometer 2.0 cm, so the effect on those
  runs is bounded at about 2 cm (`scripts/test_pavbnd_jul2025.py`).
- Offshore, `zos` has half the subtidal standard deviation of the Pantelleria
  gauge (2.7 against 5.2 cm), while inside the lagoon the rerun matches the
  gauge. This record does not separate local wind set-up from a deficit at the
  boundary.
- The forecast wind, about 13 % below the station wind reduced to 10 m, is
  validated for ICON-2I (from 8 December) with the next station record.
- The cycles from 10 December are validated with the next station record.

## Reproduction

| Script | Content |
|---|---|
| `scripts/extract_insitu_2026-11.py` | station record to UTC csv |
| `scripts/validate_forecast_ae_2026-11.py` | operational cycles against the station, wind and level by forecast day |
| `scripts/validate_forecast_subtidal_2026-11.py` | boundary, offshore and lagoon subtidal level, inverse barometer test |
| `scripts/compare_forecast_pavbnd_ae_2026-11.py` | metrics of operational and rerun cycles (`pavbnd_comparison.csv`) |
| `scripts/plot_forecast_pavbnd_summary_2026-11.py` | the three figures |

Outputs are in `outputs/forecast_validation_ae_2026-11/`.
