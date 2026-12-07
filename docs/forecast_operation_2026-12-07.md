# Daily forecast chains of the Stagnone and Valletta digital twins, operation from 27 November to 7 December 2026

The Stagnone forecast chain has completed every daily cycle since 29 November 2026 without intervention, from the download of the boundary conditions to the publication of the forecast page, in about one hour per day. The same chain, applied to the Valletta harbour model of the MaltaDT project, has produced cycles of comparable cost since 5 December. Neither forecast has yet been compared with observations, and the operation on the simit server raises questions of infrastructure, storage and purpose that are listed at the end.

## Configuration of the Stagnone chain

The chain runs the WAV+VEG member of the stratified ensemble of the Stagnone di Marsala lagoon (Sicily), namely coupled D-Flow FM and SWAN with the Posidonia canopy in the vegetation module, on 8 partitions.

| Element | Setting |
| --- | --- |
| Cycle window | cycle of day D covers D-2 to D+2, restarted from the D-2 restart file of the previous cycle with status ok |
| Cold start | from D-5, used only when no valid restart exists |
| Ocean boundary | CMEMS Mediterranean analysis and forecast (`_anfc_`), sea level every 15 min, currents, salinity and temperature daily, wave parameters as TPAR |
| Meteorology | ICON-2I of ItaliaMeteo (2.2 km, hourly) from the cycle of 8 December 2026; ECMWF IFS open data (0.25°, 3-hourly) before that date and for any day without an ICON-2I run |
| Evaporation and Charnock coefficient | ERA5 monthly means of the same month, since neither forecast provides them |
| Forcing build | Windows workstation, scheduled task at 09:30 local time |
| Model run | simit server (Linux, Xeon, 64 cores), cores assigned on socket 1 |
| Checks | wave height variance, maximum salinity and maximum water level on wet sea cells |
| Publication | forecast page of the WetWise portal on EDITO, rebuilt and uploaded at 10:30 local time, then read back and compared with the local files |

The first simulated day of each cycle is left out of the page, since it carries the adjustment to the new forcing.

## Timing from boundary conditions to publication

In each cycle from 1 to 7 December the forcing download and build took 3 to 6 min (09:30 to about 09:34), the model run 39 to 45 min (finished between 10:09 and 10:15) and the publication about 20 s (10:30). The interval from the start of the download to the published page is therefore one hour, of which about 15 min is the wait for the publication slot.

## Operation record of the Stagnone chain

Every cycle from 29 November to 7 December finished with status ok and passed the checks, each one restarted from the previous cycle.

| Cycle | Restart from | Wall time (min) | Max. salinity, wet cells | Max. water level (m) | Hs std (m) |
| --- | --- | --- | --- | --- | --- |
| 7 Dec | 6 Dec | 42 | 40.1 | 0.39 | 0.23 |
| 6 Dec | 5 Dec | 45 | 40.0 | 0.48 | 0.23 |
| 5 Dec | 4 Dec | 42 | 39.8 | 0.74 | 0.20 |
| 4 Dec | 3 Dec | 43 | 39.7 | 0.97 | 0.23 |
| 3 Dec | 2 Dec | 44 | 40.3 | 1.02 | 0.22 |
| 2 Dec | 1 Dec | 41 | 40.4 | 0.93 | 0.25 |
| 1 Dec | 30 Nov | 39 | 40.8 | 0.79 | 0.40 |
| 30 Nov | 29 Nov | 39 | 45.2 | 0.75 | 0.46 |
| 29 Nov | 28 Nov | 46 | 50.4 | 1.09 | 0.46 |

The salinity maximum above 45 in the cycles of 29 and 30 November is a single instant in one sea cell south of Favignana, inherited through the restart from the cold start of 27 November, when rain wetted land cells of the Egadi islands and left hypersaline pools that later drained to the sea. It decays to the open-sea value of about 40 by 1 December.

Intervention was limited to the first three days.

| Date | Event |
| --- | --- |
| 29 Nov | First fully autonomous cycle, from the restart of 28 November |
| 28 Nov | Cold start aborted after 5 d 17 h with 10.4 m/s in a land cell of Marettimo (bed +10 m), caused by IFS rain running down the island slope; rain switched off and checks restricted to wet cells; the relaunch from the restart of 27 November was the first restart chained between cycles |
| 27 Nov | Chain started with a cold start over 22 to 29 November; the run completed but failed the salinity check (80) in pools on land cells, and passed once the check was limited to wet cells |

## Decisions of 29 November to 7 December

| Date | Decision | Basis |
| --- | --- | --- |
| 7 Dec | ICON-2I replaces IFS for wind, pressure and rain | station and drifter comparisons below |
| 1 Dec | Autonomous publication of the forecast page at 10:30 | permanent storage key restricted to the portal prefix |
| 30 Nov | Rain kept on the mesh with land, with drying threshold `epsHu` 0.01 m, `maxVelocity` 25 m/s and `maxVelocityDiff` 5 m/s | values of the uncoupled members, which carried 68 days of winter rain on the same mesh; test cycle ok, water level unchanged within 1 mm, lagoon salinity 0.2 to 0.46 lower |
| 29 Nov | Removal of the island land cells abandoned | four variants of the partitioned mesh without land failed at the first time step, while the serial run worked |

The ICON-2I model is distributed openly through the MeteoHub portal of ItaliaMeteo under the CC BY 4.0 licence, and the forecast page names the model of each cycle as attribution. Against the AE and Mulino stations over 1 to 10 July 2025 it gives a wind speed bias of -0.2 m/s and a vector correlation of 0.93, against -1.0 m/s and 0.86 for ERA5. The IFS grid of 0.25° places the whole lagoon in one cell, and its 3-hourly steps smooth the sea breeze.

The drifter campaign of 8 and 9 July 2025 (35 drifters in 12 deployments) bounds what a forecast loses without station wind.

| Wind forcing of the WAV+VEG member, 7 to 10 July 2025 | Liu-Weisberg skill | Separation (m) | Path ratio |
| --- | --- | --- | --- |
| AE station blended with ERA5 (hindcast reference) | 0.711 | 335 | 0.94 |
| ICON-2I alone | 0.555 | 679 | 0.68 |
| ERA5 alone | 0.540 | 553 | 0.75 |

ICON-2I and ERA5 tie (mean difference per deployment +0.014). ICON-2I wins the weak south-westerly morning breeze of 8 July, which ERA5 weakens further and rotates by 30 to 40°, and loses three deployments where its direction or speed departs from the station.

MeteoHub keeps only about three days of runs, while the forcing of cycle D starts at D-3, so the chain stores the 00 UTC runs in a local cache. A day without a cached run falls back to IFS interpolated to the ICON-2I grid and hours. A one-day test cycle with the new forcing on 7 December finished ok in 13 min, with water level within 0.6 cm RMS of the published IFS cycle.

## The same chain on the Valletta model

The Valletta harbour model of the MaltaDT project (3D D-Flow FM, 12 partitions) runs the same cycle structure since 1 December, with CMEMS boundaries, IFS meteorology, a scheduled task at 09:30 and the forecast page of its hindcast portal published at 10:30 since 4 December.

| Cycle | Wall time (min) | Status |
| --- | --- | --- |
| 7 Dec | 38 | run finished, water level check failed at one coastal cell |
| 6 Dec | 38 | ok |
| 5 Dec | 36 | ok |
| 4 Dec | 354 | ok |
| 3 Dec | 290 | ok |
| 2 Dec | 521 | refined mesh v03f, time step fell to 0.8 s under north-westerly wind, stopped |
| 1 Dec | 351 | ok |

The tenfold reduction of wall time from 5 December follows the change to an automatic time step limited by horizontal outflow together with implicit upwind vertical advection of momentum, which a test against the previous setting found within 1.6 cm in water level and 5 to 7 cm/s in velocity at the stations. The larger step left isolated water level departures of metres in a few coastal cells outside the harbours, at Qawra, Dwejra (Gozo) and Żonqor Point, in one or two of the 193 output times of the cycles of 5 to 7 December. The check of 7 December stopped the cycle on one of them (2.77 m off Żonqor Point), and the page was kept on the cycle of 6 December. The cells share nodes that differ by 30 to 90 m in bed level within 120 m, owing to a line of spurious sonar pixels down to -156 m in the MEPA survey grid at Qawra and to genuine cliff and rocky relief at the other two sites. Smaller time steps moved the departures between sites without removing them. A mesh variant (v03m), whose node bed levels are the median of the 10 m survey grid over the area of each node, ran 1 to 25 January 2026 with ICON-2I forcing with no output time beyond 0.5 m (largest departure 0.31 m) at the same cost, against 71 of 673 output times on the original mesh. Its adoption awaits a comparison with the original mesh at the harbour stations. Until then the daily cycle either returns to the default time step criterion, at about 5 h per cycle, or is restarted on v03m after a spin-up, since restart files do not carry over between meshes.

## Validation against the station records

The checks establish a numerically sound run and say nothing about forecast skill, which is to be measured against the records of the lagoon stations from 27 November onward. Prof. Carmelo Nasello, responsible for the stations, is expected to deliver these records during the week of 7 December. BocaNord and BocaSud have been out of service since about 30 November, so the comparison rests on AltaVilaEst and the meteorological stations.

| Observed quantity | Model quantity | Metrics |
| --- | --- | --- |
| Water level, AltaVilaEst | water level at the station point of the observation file | bias, RMSE of the anomaly about the window mean, correlation, tidal amplitude ratio |
| Wind speed and direction, meteorological stations | 10 m wind of the forcing at the nearest grid point (IFS to 7 December, ICON-2I from 8 December) | speed bias, vector correlation, direction error |
| Rain | rain rate of the forcing | daily totals, timing of events |
| Salinity and temperature, if recorded | surface and bottom layers at the station point | bias and trend over the period |

Bias and anomaly RMSE are reported together, since RMSE² equals bias² plus RMSE_anom², and the two terms separate a datum error from dynamic skill. The datum of the AltaVilaEst level sensor is not tied to the model reference, so the bias is read as a datum check until that tie is known.

Each calendar day is simulated by up to five consecutive cycles, from D-2 to D+2, so the archived cycles give skill as a function of lead time with no further run. The forcing archive also allows IFS and ICON-2I to be compared against the station wind, over 1 to 7 December with IFS and from 8 December with ICON-2I. Delivery requires the time zone of the records, the datum and benchmark of the level sensor and the sampling interval. An automatic export from the OTT Hydras 3 server (CSV or ZRXP by SFTP) would let the chain fetch the records daily.

## Open questions on continued operation

Both chains currently run on simit, a departmental Linux server, driven by scheduled tasks on a Windows workstation that must stay on mains power with the user session open. The following points require a decision before the forecasts are run beyond the present test.

1. Continuation. The chains can keep running while validation is prepared, or be stopped after the archive of 27 November to 7 December, which already supports the validation described above.
2. Infrastructure. Daily operation on simit requires the server to stay on, or remote power control through its iDRAC interface so that the chain can switch it on and off. The alternatives are another Unipa machine or an external service such as the EDITO Datalab, where the model has already been run, and the orchestration would move from the workstation to the server in any of these cases.
3. Storage. A complete Stagnone cycle occupies about 15 GB and a Valletta cycle about 7 GB, or about 8 TB per year for both, against 11 TB free on the simit storage volume. A policy is needed on which outputs to keep (full map files, restart files, station series, the fields regridded for the portal) and for how long.
4. Products. The intended outputs of the forecasts determine the answers above, whether a publication on forecast skill and lead time, science communication through the public portal, operational use by the lagoon reserve or the Maltese partners, or support to the WetWise project deliverables.
