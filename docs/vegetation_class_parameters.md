# Vegetation classes of the Stagnone and their parameters in D-Flow FM

*Fields written by `scripts/build_veg_fields_from_arl.py` from the classified map of August 2023 (`data/processed/planet2023_rf_v3/`). Module setup in [fm_veg_module_setup.md](fm_veg_module_setup.md).*

The cover scenarios of RQ4 ([research_questions_status.md](research_questions_status.md)) start from the classified maps of Maltese et al. (2025), a LightGBM classification of 2 m QuickBird, WorldView-2 and Pléiades images of 2003 to 2023 checked against 79 field points (overall accuracy 0.84). Its legend separates eleven classes, several of which combine two plants or a plant and its epiphytes, whereas the vegetation module of FM holds a single canopy per cell. The parameters of each class, the evidence behind them and the treatment of the mixed classes are set out below.

## 1. Canopy in the vegetation module

The `[veg]` module of FM reads per flow node a stem height, a stem density and a stem diameter (`stemheight`, `stemdensity`, `stemdiameter` of `initialFields.ini`), with a single drag coefficient `Cdveg` and a single vegetation density `Rhoveg` for the whole domain. Each node therefore carries one canopy, and two plants sharing a node cannot enter with their own heights. The parameters in use, applied to the two canopy classes of the classified map, are the following.

| Class | `stemheight` (m) | `stemdensity` (m⁻²) | `stemdiameter` (m) | Basis |
|---|---|---|---|---|
| *Posidonia oceanica* | 0.40 | 3000 × cover | 0.010 | 500 shoots/m² × 6 leaves of 1 cm (Ciraolo et al., 2006); canopy height from the submergence of Prinos et al. (2010) |
| *Cymodocea nodosa* | 0.15 | 2400 × cover | 0.004 | 800 shoots/m² × 3 leaves of 4 mm; leaf width, leaves per shoot and undeflected canopy of 0.17 m measured by Morris et al. (2008), shoot density between 520 in their flume and 925 to 1925 in the field (Cancemi et al., 2002) |

*The fractional cover of each class in the cell multiplies the density only. `Cdveg` = 0.8 and `Rhoveg` = 900 kg/m³ apply to both classes.*

## 2. Density and leaf length of *Posidonia* in the Stagnone

La Loggia et al. (2004) sampled the meadow of the northern basin in November 2000 at 1 m depth, in two sectors of reef formations where the leaves emerge at low tide, with quadrats of 40 × 40 cm and lepidochronology of the orthotropic rhizomes.

| Quantity | Sector 5 (inner) | Sector 2 (outer) | Value in use |
|---|---|---|---|
| Shoot density (shoots/m²) | 196.9 ± 42.7 | 337.5 ± 97.5 | 500 |
| Leaves per shoot and cycle | 6.3 ± 0.9 | 7.2 ± 0.7 | 6 |
| Leaves per square metre | about 1240 | about 2430 | 3000 |
| Mean leaf length (cm) | 26.7 | 38.9 | canopy height 40 |

*Leaves per square metre as the product of the two means. Leaf length from the regression of total leaf length on sheath length, y = 25.50 + 6.38 x.*

The authors place these densities below the Mediterranean range at the same depth, with the inner sector lowest, and the product of shoots and leaves gives 0.41 to 0.81 of the leaf density in use. The mean leaf length of 0.27 to 0.39 m bounds the canopy height from above, since a canopy cannot stand taller than its leaves, so the height of 0.40 m lies at or above the leaf length of these sectors. The frontal area per unit volume n D of the measured meadow is 12 to 24 m⁻¹ against 30 m⁻¹ in use, and the product n D h, which sets the drag of the canopy over the column, is 0.41 to 0.81 of the value in use with the canopy height in use and 0.28 to 0.79 with the canopy height taken at the mean leaf length. The density of 500 shoots/m² of Ciraolo et al. (2006) is the natural range they quote for the species, not a measurement in the lagoon, and the sectors of La Loggia et al. (2004) are the only measurement of the lagoon among the sources at hand.

## 3. Classes of the classified maps

The eleven classes of Maltese et al. (2025) are grouped below by the canopy they carry in the model. The share of each class in the map of 2023, as digitized from their Fig. 5 and grouped into seven classes, is given where it exists.

| Class of Maltese et al. (2025) | Share in 2023 (%) | Canopy in `[veg]` | Bed roughness | Status |
|---|---|---|---|---|
| Unvegetated | 17.7 | none | sand | in use |
| Unvegetated, anaerobic | in the above | none | sand | in use |
| Dead matte | not separated | none | matte relief | hypothesis |
| *Cymodocea* | 5.2 | *Cymodocea* | sand | in use |
| *Cymodocea* with *Caulerpa* | 12.2 | *Cymodocea* | *Caulerpa* | proposed |
| *Posidonia* with *Caulerpa* | 22.8 | *Posidonia* | *Caulerpa* | proposed |
| *Posidonia* with epiphytes | 17.0 | *Posidonia*, larger effective diameter | sand | hypothesis with sensitivity |
| *Posidonia*, inner meadow | not separated | *Posidonia*, density of sector 5 | sand | proposed |
| *Posidonia*, outer meadow | not separated | *Posidonia*, density of sector 2 | sand | proposed |
| *Posidonia*, atolls and banks | 12.8 | *Posidonia*, height up to the depth | sand | proposed |
| Reef plateau | 12.4 | none | rock, Manning 0.028 | in use |

*Shares of the digitized map in [planet2023_rf_v3](../data/processed/planet2023_rf_v3/), whose seven classes merge some of the eleven of the legend.*

### 3.1 *Caulerpa prolifera* as roughness of the bed

*C. prolifera* forms a low canopy of fronds on stolons, a few centimetres high, below the *Posidonia* and *Cymodocea* canopies with which it shares the mixed classes. With ten uniform sigma layers the bottom layer of a 1 m column is 0.10 m thick, so a canopy of that height lies within it and acts on the flow as a resistance of the bed rather than as a drag distributed over the column. The mixed classes therefore keep the seagrass canopy in `[veg]` and add the *Caulerpa* as a roughness height of the bed in the spatial friction field of the run, which FM applies at the bed independently of the canopy. Hendriks et al. (2010) compared in one flume the canopies of three *Caulerpa* species with *P. oceanica* and *C. nodosa* and found that the *Caulerpa* beds reduce the hydrodynamic forces at the sediment surface as much as the seagrasses or more. Their densities and the reduction of velocity in each canopy are to be read from the full text, and the roughness height of the *Caulerpa* class is to be set from them. No drag coefficient of *C. prolifera* has been found among the sources consulted.

### 3.2 Epiphytes on *Posidonia*

Epiphytes add mass and frontal area to the leaves and change their stiffness. No quantitative measure of the change of drag of *P. oceanica* leaves by epiphytes has been found among the sources consulted, so the class carries the *Posidonia* canopy with a larger effective stem diameter, declared as a hypothesis and bounded by a sensitivity run of the diameter between 0.010 and 0.015 m.

### 3.3 Two canopies in one cell

Where a cell of the mesh contains *Posidonia* and *Cymodocea* in fractions f_P and f_C, the single canopy of FM is taken with the height of the class of larger frontal area and the density that conserves the drag of the two over the column, n D h = f_P n_P D_P h_P + f_C n_C D_C h_C. With the values in use the *Posidonia* term is about 8 times the *Cymodocea* term at equal cover, so the rule changes the canopy of a mixed cell by little and gives the *Cymodocea* its weight only where it dominates the cover.

## 4. Matters open

1. The leaf density of *Posidonia* in use exceeds the measurement in the lagoon by a factor of 1.2 to 2.4, and its canopy height reaches the mean leaf length. A run with the densities of La Loggia et al. (2004) and a canopy height of 0.30 m bounds the effect on the present case before the cover scenarios are built.
2. The roughness height of the *Caulerpa* class requires the densities and velocities of Hendriks et al. (2010).
3. The density of *Posidonia* in the mixed class with *Caulerpa* may be lower than in the pure meadow, since *Cymodocea* and *Caulerpa* partially replace the *Posidonia* where the conditions of the lagoon worsen for it (La Loggia et al., 2004), and no measurement separates the two.
4. The vector maps of the eight dates of Maltese et al. (2025) have been requested from the authors. With them the fields of each date follow from the table of Section 3 without the classification of PlanetScope images.

## References

Cancemi, G., Buia, M. C. and Mazzella, L. (2002). Structure and growth dynamics of *Cymodocea nodosa* meadows. *Scientia Marina* 66(4), 365–373.

Ciraolo, G., Ferreri, G. B. and La Loggia, G. (2006). Flow resistance of *Posidonia oceanica* in shallow water. *Journal of Hydraulic Research* 44(2), 189–202.

Hendriks, I. E., Bouma, T. J., Morris, E. P. and Duarte, C. M. (2010). Effects of seagrasses and algae of the *Caulerpa* family on hydrodynamics and particle-trapping rates. *Marine Biology* 157(3), 473–481.

La Loggia, G., Calvo, S., Ciraolo, G., Mazzola, A., Pirrotta, M., Sarà, G., Tomasello, A. and Vizzini, S. (2004). Influence of hydrodynamic conditions on the production and fate of *Posidonia oceanica* in a semi-enclosed shallow basin (Stagnone di Marsala, Western Sicily). *Chemistry and Ecology* 20(3), 183–201.

Maltese, A., Buccafusco, S., La Guardia, M., Lo Brutto, M., Nizza, S., Nocera, G. A. and Speciale, N. A. (2025). Diachronic analysis of vegetation dynamics in the Stagnone di Marsala lagoon through satellite images. *Proceedings of SPIE* 13666, 1366602.

Morris, E. P., Peralta, G., Brun, F. G., van Duren, L., Bouma, T. J. and Pérez-Lloréns, J. L. (2008). Interaction between hydrodynamics and seagrass canopy structure. *Limnology and Oceanography* 53(4), 1531–1539.

Prinos, P., Stratigaki, V., Manca, E., Losada, I., Lopez Lara, J., Sclavo, M., Cáceres, I. and Sánchez-Arcilla, A. (2010). Wave propagation over *Posidonia oceanica*, large scale experiments. *Proceedings of the HYDRALAB III Joint User Meeting*, Hannover.
