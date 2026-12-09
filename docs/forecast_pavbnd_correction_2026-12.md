# Inverse barometer at the open boundary of the daily forecast cycles

Daily forecast cycles of the Stagnone di Marsala model (D-Flow FM coupled with
SWAN) compared with the water level gauge of Altavilla Est, on the eastern
shore of the lagoon, from 26 November to 5 December 2026. The station record
was provided by C. Nasello (University of Palermo).

## Boundary configuration

The open boundary level is the sea surface height `zos` of the CMEMS
Mediterranean analysis and forecast (MEDSEA_ANALYSISFORECAST_PHY_006_013).
With `pavBnd = 101330 Pa` in the MDU, D-Flow FM adds to that level the inverse
barometer (pavBnd − p_atm)/(ρ g), computed from the local air pressure. The
Mediterranean NEMO configuration behind `zos` is itself forced by air pressure
(Oddo et al., 2014, Geoscientific Model Development 7, 3001), so the pressure
response enters the boundary twice. With `pavBnd = 0` the correction is off and
the boundary level is `zos` alone.

The two configurations were run over the same ten days with the same mesh,
forcing files and initial state, and differ only in `pavBnd`.

## Model error and air pressure

![Subtidal model error against the inverse barometer](../outputs/forecast_validation_ae_2026-11/pavbnd_fig2_mechanism.png)

With 101330 Pa the subtidal error at Altavilla Est follows the inverse
barometer with a slope of 1.25, close to the slope of 1 expected of a
correction counted twice. With `pavBnd = 0` the slope falls to 0.22. The same
test on the Pantelleria-Scauri gauge (JRC TAD 660), offshore, gives the
smallest error for `zos` without correction (2.7 cm, against 4.5 cm with it).

## Water level at Altavilla Est

![Water level anomaly and 25 h mean at Altavilla Est](../outputs/forecast_validation_ae_2026-11/pavbnd_fig1_series.png)

The model with 101330 Pa stands about 12 cm above the gauge during the low
pressure of 26 to 28 November and up to 7 cm below it during the high pressure
of 3 to 5 December. The model with `pavBnd = 0` follows the gauge in both
periods. Levels are anomalies about the mean of each series, since the gauge
has no datum in common with the model.

## Error by component and forecast day

![RMSE against the gauge, before and after](../outputs/forecast_validation_ae_2026-11/pavbnd_fig3_rmse.png)

| | Before | After |
|---|---|---|
| RMSE, full level | 8.9 cm | 3.9 cm |
| correlation, full level | 0.71 | 0.90 |
| standard deviation of the 25 h mean (gauge 5.1 cm) | 11.1 cm | 5.7 cm |

The error falls in every component and on both forecast days. The tide and
seiche band improves as well, since the subtidal level sets the water depth
over the inlets and with it the tidal exchange. The forecast days rest on four
to five days of record. The wind forcing does not depend on `pavBnd`, and its
mean speed against the station anemometer is within 2 %.

## Operational configuration

- The daily cycles run with `pavBnd = 0` from the cycle of 10 December 2026,
  restarted only from runs under the same setting.
- The hindcasts of July 2025, including the runs of the manuscript on waves and
  vegetation in the lagoon, keep 101330 Pa.

## Open points

- The effect of the correction on the July 2025 hindcasts has not been
  measured. Summer pressure varies less than in this window.
- Offshore, `zos` has half the subtidal standard deviation of the Pantelleria gauge
  (2.7 against 5.2 cm), while inside the lagoon the model
  matches the gauge. This record does not separate local wind set-up from a
  deficit at the boundary.
- The anemometer stands 2 m above ground and the forcing is the 10 m wind. A
  logarithmic profile with a roughness length of 1 mm puts the 10 m wind about
  20 % above the 2 m wind, so the forcing may be slow by up to that fraction.
- The cycles from 10 December are validated with the next station record.

## Reproduction

| Script | Content |
|---|---|
| `scripts/extract_insitu_2026-11.py` | station record to UTC csv |
| `scripts/validate_forecast_subtidal_2026-11.py` | boundary, offshore and lagoon subtidal level, inverse barometer test |
| `scripts/compare_forecast_pavbnd_ae_2026-11.py` | metrics of both configurations (`pavbnd_comparison.csv`) |
| `scripts/plot_forecast_pavbnd_summary_2026-11.py` | the three figures |

Outputs are in `outputs/forecast_validation_ae_2026-11/`.
