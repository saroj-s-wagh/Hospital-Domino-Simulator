# Methodology

## Sources

| Data | Source |
| --- | --- |
| Hospitals | [CMS Hospital General Information](https://data.cms.gov/provider-data/dataset/xubh-q36u), general, critical access and rural emergency hospitals with an ER |
| Missing ERs | [State hospital list](https://info.ncdhhs.gov/dhsr/data/Hllistco.pdf), state Certificate of Need filings and hospital websites, December 2026 |
| ER visits a year | [CMS Timely and Effective Care](https://data.cms.gov/provider-data/dataset/yv7e-xc69), measure OP_22, 2024 |
| ER visits for 10 single sites | State Certificate of Need filings, 2023 and 2024 |
| People | 2020 Census, block group centers of population |
| Roads | Census TIGER/Line 2023 primary and secondary roads |
| Addresses | Census Geocoder, Census landmarks and roads |
| Rural or city | USDA Rural-Urban Continuum Codes 2023 (4 to 9 = rural) |

## Steps

1. **ER list.** `data/medicare_er_list.csv` holds the Medicare list for North Carolina and its neighbors, with a location for each ER. `data/er_site_changes.csv` holds every correction. Only North Carolina and seven ERs just over its Virginia and South Carolina lines were checked and corrected.
2. **Drive times.** Shortest route (Dijkstra) from every ER to every neighborhood within 90 minutes, over 7.9 million road segments. Assumed speeds: 65 mph on highways, 50 on other US and interstate routes, 43 on the remaining main roads, 25 for getting to and from them.
3. **Closure.** Each neighborhood moves from its nearest ER to its second nearest. If there is none within 90 minutes, 90 is used, so the added time is a minimum.
4. **ER visits.** Medicare reports one total per license. Where a filing gives a figure for one site, it is used. The rest of the total is split by how many people live nearest to each site.
5. **Score.** Each ER is ranked only against other North Carolina ERs.
6. **Likely to get busier.** Up to three ERs, from drive time and size.

People counts include residents of neighboring states whose nearest ER is in North Carolina.

## Where the visit counts come from

| Basis | ERs |
| --- | --- |
| Reported to Medicare for that hospital | 68 |
| Published for that site | 10 |
| Share of a license total | 52 |
| Estimated from hospital size, staff and revenue, because none was reported | 7 |

Visits are 20% of the score. Without them, 8 of the top 10 ERs stay in the top 10.

## Tests

**Drive times.** On 140 trips, a public routing service (OSRM) gave times about 15% longer than these. The two agreed on which side of 30 minutes a trip fell 86% of the time.

| If every drive were | Critical ERs |
| --- | --- |
| 15% shorter | 24 |
| 10% shorter | 31 |
| as estimated | **50** |
| 10% longer | 63 |
| 15% longer | 69 |

**Approximate pins.** Leaving out any one of the seven ERs placed at a cross street, five in North Carolina and two next door, does not change the count of 50.

**A second calculation.** The people counts were worked out again in Python, separately from the SQL. All 137 matched.

**Data checks.** `sql/05_data_checks.sql` runs 15 checks. All pass.

**Patient numbers.** An earlier model that estimated how many patients each nearby hospital would gain was tested on real closures across the US. It explained under 10% of the changes, so this project gives a shortlist and no patient numbers. The shortlist itself has not been tested in North Carolina.

## Limits

- Military and veterans hospitals are left out, even where they treat some civilians.
- People are placed where they lived in the 2020 Census.
- For four Charlotte-area ERs (SouthPark, Providence, Mountain Island, Huntersville) the license they belong to is assumed. This affects only visit estimates.
- Sites open and close. The ER list is as of December 2026.
- The 30-minute line is a common planning threshold, not a medical cutoff.
- Close scores are not meaningful differences.

## Related work

Similar ideas exist: an [Oklahoma closure scenario](https://github.com/cjmuldoon/plotlay-rural-hospitals), the [Yale Forecast Lab](https://markets.healthcareaffordabilitylab.org/forecast-lab/usa) on hospital competition, and a [study of 53 rural closures](https://pmc.ncbi.nlm.nih.gov/articles/PMC9633382).
