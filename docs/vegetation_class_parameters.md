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
| *Cymodocea* with *Caulerpa* | 12.2 | equivalent canopy of *Cymodocea* and *Caulerpa* (Section 3.3) | sand | proposed |
| *Posidonia* with *Caulerpa* | 22.8 | equivalent canopy of *Posidonia* and *Caulerpa* (Section 3.3) | sand | proposed |
| *Posidonia* with epiphytes | 17.0 | *Posidonia*, larger effective diameter | sand | hypothesis with sensitivity |
| *Posidonia*, inner meadow | not separated | *Posidonia*, density of sector 5 | sand | proposed |
| *Posidonia*, outer meadow | not separated | *Posidonia*, density of sector 2 | sand | proposed |
| *Posidonia*, atolls and banks | 12.8 | *Posidonia*, height up to the depth | sand | proposed |
| Reef plateau | 12.4 | none | rock, Manning 0.028 | in use |

*Shares of the digitized map in [planet2023_rf_v3](../data/processed/planet2023_rf_v3/), whose seven classes merge some of the eleven of the legend.*

### 3.1 *Caulerpa prolifera*

*C. prolifera* forms a low canopy of fronds on stolons, below the *Posidonia* and *Cymodocea* canopies with which it shares the mixed classes. Hendriks et al. (2010) measured in the racetrack flume of NIOO, Yerseke, at free-stream velocities of 0.05 and 0.10 m/s, a bed of *C. prolifera* collected at about 5 m depth off Mallorca, and compared it with *P. oceanica* and *C. nodosa* measured in the same flume.

| Species | Fronds or leaves (m⁻²) | Length (m) | Leaf area index | Reduction of the flow in the canopy at 0.05 / 0.10 m/s (%) |
|---|---|---|---|---|
| *C. prolifera* | 2003 | 0.06 | 0.98 | 76.0 / 64.0 |
| *P. oceanica* | 761 to 785 | 0.13 | 0.77 to 0.80 | 69.6 / 74.9 |
| *C. nodosa* | 1820 | 0.18 | 1.67 | 34.9 / 30.5 |

*Tables 1 and 2 of Hendriks et al. (2010). The P. oceanica values come from an earlier experiment of the same group on winter shoots with short upright leaves, and the C. nodosa values from Morris et al. (2008). The reduction is that of the flow integrated from the bed to the canopy height, against bare sand.*

The flow through the *C. prolifera* canopy is reduced as much as through the *Posidonia* canopy of the same flume, without significant difference between the two, and twice as much as through the *Cymodocea*, whose flexible leaves bend into the flow. The frond area LAI/n of 4.9 cm², for elliptic fronds 6 cm long, gives a width of about 1 cm, so the *Caulerpa* canopy carries n D h ≈ 2003 × 0.010 × 0.06 = 1.2, against 1.4 for the *Cymodocea* in use and 7.2 to 12 for the *Posidonia* with the densities of Section 2 and of Table 1. In the class shared with *Cymodocea* the *Caulerpa* nearly doubles the drag product of the canopy, and in the class shared with *Posidonia* it adds 10 to 17 per cent.

A canopy of 6 cm lies within the bottom sigma layer where the depth exceeds 0.6 m and spans two or more layers in the shallower reaches. Its treatment as a roughness height of the bed would require a conversion from canopy parameters to a Nikuradse height that none of the sources gives, so the *Caulerpa* enters the mixed classes through the equivalent canopy of Section 3.3, with the parameters of the flume. The density of *Caulerpa* in the lagoon has not been measured, and the bed of Mallorca is taken as the value of a dense bed. No drag coefficient of *C. prolifera* has been found among the sources consulted.

### 3.2 Epiphytes on *Posidonia*

Epiphytes add mass and frontal area to the leaves and change their stiffness. No quantitative measure of the change of drag of *P. oceanica* leaves by epiphytes has been found among the sources consulted, so the class carries the *Posidonia* canopy with a larger effective stem diameter, declared as a hypothesis and bounded by a sensitivity run of the diameter between 0.010 and 0.015 m.

### 3.3 Two canopies in one cell

Where a cell of the mesh contains two canopies, *Posidonia* and *Cymodocea* in separate fractions of its area or a seagrass and *Caulerpa* in a mixed class, the single canopy of FM keeps the height and the diameter of the plant of larger drag product and takes the density that conserves the drag of the two over the column, n D h = Σ fᵢ nᵢ Dᵢ hᵢ, with fᵢ the cover of each plant in the cell. In the mixed classes of the map, which give no separate cover for the two plants, both take the cover of the class. With the values in use the *Posidonia* term is about 8 times the *Cymodocea* term at equal cover, so a cell shared by the two seagrasses changes little, whereas the class of *Cymodocea* with *Caulerpa* keeps the height of 0.15 m and the diameter of 4 mm of the *Cymodocea* with a density of about 4400 m⁻² against 2400.

The conservation of n D h holds for plants of similar height only. In the summer cases of [lagoon_renewal_seasonal.md](lagoon_renewal_seasonal.md), Section 12, the renewal time of the lagoon varies about as the 0.2 power of the leaf density of *Posidonia* and as the first power of its canopy height, so that two canopies of equal n D h and different heights do not renew the lagoon at the same rate. In a dense submerged canopy the flow passes mainly above it, and a plant lower than the canopy adds drag where the flow is already slow. The equivalent canopy of *Cymodocea* with *Caulerpa*, which places the drag of fronds 6 cm long at the height of 0.15 m, therefore bounds the effect of the *Caulerpa* from above, and the *Cymodocea* canopy alone bounds it from below. The mixed classes enter the cover scenarios with the pair of bounds, and the same holds for the class of *Posidonia* with *Caulerpa*, where the *Caulerpa* adds 10 to 17 per cent of n D h.

## 4. Matters open

1. The leaf density of *Posidonia* in use exceeds the measurement in the lagoon by a factor of 1.2 to 2.4, and its canopy height reaches the mean leaf length. With the mean leaf density of the two sectors of La Loggia et al. (2004), 1800 m⁻² for 267 shoots/m² of 6.75 leaves, the renewal time of the lagoon in summer shortens from 39 to 35 days at the canopy height of 0.40 m and to 26 days at 0.30 m ([lagoon_renewal_seasonal.md](lagoon_renewal_seasonal.md), Section 12). The canopy height is thus the parameter of the canopy on which the renewal depends most, and the lagoon offers no measure of it besides the leaf length, which bounds it from above, while the deflection of the leaves by the current lowers it further.
2. The density of *C. prolifera* in the lagoon has not been measured, and the bed of Hendriks et al. (2010) at 5 m off Mallorca may not represent the beds of a lagoon 1 m deep.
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
