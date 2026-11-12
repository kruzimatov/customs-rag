# Known corpus issues

The dataset is correct as of **12 November 2026** and only as the corpus states the law. Collected from Stages 0 to 2.

## Policy

- **Conflict**: two documents in the corpus give different answers and the answer depends on which wins. Do not write the item; judges fail it, reviewers drop it.
- **Ended by its own date**: the document's own text sets an end date that has passed. Allowed only as a deliberate item, at most one per batch: the question asks about now, the answer says the rule ended and when, citing the пункт with the date.
- **Replaced**: a newer document in the corpus rewrites the rule. The answer follows the newer act and cites it; cite the older one only if it still says the same.
- An item that rests on an entry below must handle it by this policy.

## Ended or replaced

| Document | Issue |
|---|---|
| `lex-3838687` | Узчармсаноат benefits ended 1 Jan 2023; ПП-3693 p-9 was rewritten by УП-6011 (`lex-4861560/part-2/p-18`) from Oct 2020 |
| `lex-4649357` | Pharma and lab equipment exemption ended 1 Jan 2022, still marked in force; whole table is one ID (`pril-1`) |
| `lex-3020219`, `lex-3056981` | Tax benefits now set by Tax Code art. 471-474 (`lex-4674893`): land, property, water tax only |
| `lex-3765553` (ПП-3756) | 3-year cap on duty benefits overtaken by УП-101 p-9г (`lex-5947782/main/p-9`): since 1 Jul 2022 duty benefits only by law |
| `lex-1912510` | Repealed by `lex-7761056/pril-8/p-1` |
| `lex-1504698` | 2009 fee rates, repealed |
| `lex-3802366/pril-1` | Tariff footnote * expired 1 Jan 2026; car rows (8703) carry footnote marks that match no printed footnote: never quote an exact car rate |
| `lex-2815342` | Fees in minimum wages, a unit since replaced by БРВ: give no amount |
| `lex-1899503` | 2011 temporary one-window export regulation, an experiment at selected posts; export certificates now via «Единое окно» (`lex-3540097/pril-10`) |
| `lex-3836280` | Courier parcel flow (2018) superseded by `lex-7816457/pril-16` (2025, in force 8 Feb 2026), also the courier parts of `lex-3916470` (`pril-1/p-3`, `pril-33`) |
| `lex-3916470` | Prior electronic information: restated by `lex-4673989/main/p-2` (2019) and `lex-5429990/pril-16`, `part-17` (2021); short-haul deadline now "во время вылета" |
| `lex-3604605` | Customs exemption in p-6 ended 1 Jan 2021 |
| `lex-4587239` p-6 | Names as its basis an annex repealed by resolution No. 277 (2023, `lex-6524632`) |

## Conflicts

| Matter | Sides |
|---|---|
| Transit deposit refund | `lex-7180781/pril-1/p-18`, `p-20` (automatic) vs Customs Code art. 340, 341 (on application, 2 working days) |
| Re-presenting E-archive documents in transit | `lex-6334883/pril-1/p-10` vs `p-16`, `p-22`, `pril-2` |
| Off-hours customs time | `lex-5343844` (18:00 to 09:00) vs `lex-7357270/pril-1` item 3 (from 1 Jan 2026: approved schedules, business consent) |
| Marking start dates: drinks | `lex-5936141/pril-7/p-5` (1 Oct 2022) vs `lex-5118476`, `lex-7468249/pril-1/p-1` (1 Mar 2024) vs `lex-6266709/main/p-2` (cans, 1 Aug 2024) |
| Marking start dates: appliances | `lex-5936141/main/p-2` (three groups) vs `lex-5118476`, `lex-7468249` (15 Apr 2022 for all codes) |
| Marking: batteries (8507) | `lex-5936141/pril-2` vs `lex-5118476` (1 Jan 2026) vs `lex-7468249` (not listed) |
| Marking: fertilisers | Pilot only; final dates set later per HS code, no decision in the corpus |
| Storage term after breakdown in transit | Customs Code art. 119 vs art. 225 |
| Processing of goods | `lex-5980252` vs Customs Code art. 70, 71, 75; current regulation `lex-7711036` (2025) |
| Founders' payout from benefit savings | 2016 Положение only; Tax Code art. 472 p-5 silent |
| Transit exit | `lex-451458` (status unknown) 5-day rule vs Code art. 120 limit |
| Dangerous-goods transit permit deadline and term | `lex-31497` art. 11 (up to 90 days) vs `lex-249633/pril-3/p-17` (30 days) |
| Paid services at border crossings: who may provide them | `lex-2920911` (businesses and state institutions; status unknown) vs `lex-5170828/pril-1/p-2` (businesses only) |
| Wild-animal import/export permit review term | `lex-2485767/pril-10/p-36`, `p-44` (15, up to 30 working days) vs `lex-5871129/pril-70` item 8 (10, up to 20) |
| CITES permit fees | `lex-2485767/pril-15/p-24`, `p-32` (fee for review and for issue) vs `lex-5871129/pril-71` items 6-7, note 3 and `lex-2485767/pril-13` (application fee only; none for the permit on import or re-export) |
| Art-expertise certificate for craft exports | `lex-3718773/pril-1/p-3` (required) vs `lex-279301/pril-10` (folk-craft items of the last 50 years need no export certificate) |
| E-commerce export value threshold | `lex-196032/pril-1/p-4` (up to 3,000 USD) vs `lex-2431706/main/p-3` (up to 5,000 USD) |
| Body that issues cultural-property export certificates | `lex-13906` st-5 (Ministry of Culture) vs `lex-279301`, `lex-5871129/pril-65` (Agency for Cultural Heritage) |
| Quarantine permit suspension on the holder's request | `lex-3540097/pril-5/p-29` (up to one month) vs `p-39` (up to six months) |
| Phytosanitary certificate deadline for exports | `lex-3403514/main/p-7` (1 working day) vs `lex-3540097/pril-9/p-13` (5 working days) |
| Export invoice prepayment and value adjustment | `lex-3403514/main/p-1` (100%, adjusted) vs `lex-4213594` (50%; p-8 not adjusted) |

## Gaps and defects

- `lex-5936141` cut off after `main/p-5`, some пункты missing. Customs Code art. 331 may be cut off.
- `lex-7357270` (fees 2025) has status unknown; its text is merged into `lex-6334883/main/p-3`.
- `lex-4966540` p-29 refers to a paragraph that does not match p-26.
- No fee for an inspection-complex scan anywhere in the corpus.
- `lex-4812424/pril-1/p-24¹` is referred to but missing from the corpus.
- `lex-3470834` (УП-5215) has no `main/p-2` or `main/p-5` in the corpus, so export-contract registration cannot be fully answered; contracts are now entered into ЕЭИСВО by the business (`lex-4812424/main/p-1`, amended by `lex-7387486`).
- `lex-3500042/pril-1` footnote read literally allows list C ozone-depleting substances only used or recycled, while the quota table (`pril-3`) and permit form (`lex-5871129/pril-51`) show new HCFC-22 imported under quota.
- SEZ directorates: 2017 charters (state unitary enterprise) replaced by the SEZ Law `lex-4737514/main/st-24` (2020, state institution, other functions).
