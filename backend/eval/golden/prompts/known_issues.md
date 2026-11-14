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
| `lex-5313465` | Customs audit regulation (КМ № 101, 2021) repealed by `lex-7816457/pril-23/p-22` from 8 Feb 2026, still marked in force; new regulation `lex-7816457` pril-7 |
| `lex-5788310` | Postal and courier procedure (КМ № 767) repealed by `lex-7816457/pril-23/p-23` from 8 Feb 2026, still marked in force |
| `lex-7468249` | Fertiliser marking pilot (part-2, `pril-3` to `pril-5`) ended 31 Oct 2025 by its own dates (`pril-1/p-2` item 5) |
| `lex-7656521` | WTO notification procedure marked in force from 23 Jul 2025 but effective only from WTO accession (`main/p-2`) |
| `lex-6598337` | 2023 SEZ regulation: land by online auction (`pril-1/p-16`, `p-20` to `p-22¹`, `pril-2`) overtaken by `lex-7420301/main/p-3` item в (2025): direct lease by Cabinet resolution after the commission picks the best offer |
| `lex-67268` | 1997 Customs Service Law: st-7 limits forced bank collection to deferred or instalment payments; Customs Code art. 351 covers any customs-payment debt and governs; still names the Государственный таможенный комитет |
| `lex-5485658/pril-2/p-21` | 10-day visa-free stay for Afghan citizens in «Термез» replaced by `lex-6921780/main/p-1` (2024): any foreigner, up to 15 days |
| `lex-5500359` | Purchase and sale contract amendments (pril-1/p-1, p-3, p-6 second paragraph, part-2/p-7 item 24¹, p-11 codes 18 and 19, p-13) overtaken by `lex-7387486/pril-1/p-1` (2025); the 30/60 bank-day grace in part-2/p-8 is not in current `lex-4812424/pril-1/p-27`; `pril-1/p-23` rewritten by `lex-7387486/pril-1/p-1` item г (current text `lex-4812424/pril-1/p-23`, long-term contract exception survives only in `p-27`) |
| `lex-5429990` | Pilot projects ended by their own dates (latest 31 Oct 2025); only the prior-information Положение (part-17) is usable |
| `lex-5249376/pril-2` | Mandatory conformity assessment list replaced in full by `lex-7080176/pril-31/p-3` (2024); the sanitary list `pril-1` is still current (`lex-7840540/pril-1/p-2`) |
| `lex-4966445` | УП-6044 licensing procedures restated by the Law `lex-5511900` (2021); its annexes 1-5 are Uzbek-only |
| `lex-3765553` (ПП-3756) | 3-year cap on duty benefits overtaken by УП-101 p-9г (`lex-5947782/main/p-9`): since 1 Jul 2022 duty benefits only by law |
| `lex-1912510` | Repealed by `lex-7761056/pril-8/p-1` |
| `lex-1504698` | 2009 fee rates, repealed |
| `lex-3802366/pril-1` | Tariff footnote * expired 1 Jan 2026; car rows (8703) carry footnote marks that match no printed footnote: never quote an exact car rate |
| `lex-2815342` | Fees in minimum wages, a unit since replaced by БРВ: give no amount |
| `lex-1899503` | 2011 temporary one-window export regulation, an experiment at selected posts; export certificates now via «Единое окно» (`lex-3540097/pril-10`) |
| `lex-3836280` | Courier parcel flow (2018) superseded by `lex-7816457/pril-16` (2025, in force 8 Feb 2026), also the courier parts of `lex-3916470` (`pril-1/p-3`, `pril-33`) |
| `lex-3916470` | Prior electronic information: restated by `lex-4673989/main/p-2` (2019) and `lex-5429990/pril-16`, `part-17` (2021); short-haul deadline now "во время вылета" |
| `lex-3604605` | Customs exemption in p-6 ended 1 Jan 2021 |
| `lex-4294054` | Customs inspection instruction largely restated by `lex-7816457/pril-1` (2025, in force 8 Feb 2026), which does not repeal it; cite both where they agree |
| `lex-4396721/main/p-2` | VAT registration of importers overtaken by Tax Code `lex-4674893/main/st-237` (since 2020 every legal entity is a VAT payer) |
| `lex-4117764/main/p-1` | SEZ investment application approval moved by the SEZ Law `lex-4737514/main/st-7` to the regional heads; land now leased by Cabinet resolution after the Government commission's choice (`lex-7420301/main/p-3`) |
| `lex-4284433` | Leather and fur raw-material export monitoring and the 10% fund fee cancelled from 1 Jul 2025 by УП-47 (`lex-7432084`); export duty now 30% on HS 4101-4103 (`pril-1`) |
| `lex-4861560/part-2` | p-13 (road-construction goods exemption) deleted by УП-101 (`lex-5947782/part-11/p-17`, `pril-3`); several other benefits there ended 2021-2023 |
| `lex-4763528` | 2020 SEZ «Термез» charter (state unitary enterprise), same issue as the 2017 SEZ charters |
| `lex-4182349` | Ministry of Investment and Foreign Trade renamed: Ministry of Investment, Industry and Trade (`lex-7420301/main/p-6`) |
| `lex-4587239` p-6 | Names as its basis an annex repealed by resolution No. 277 (2023, `lex-6524632`) |
| `lex-828392` | 1997 Положение о ГТК (status unknown) replaced by the Положение о Таможенном комитете при МЭФ (`lex-7452091/main/p-3`, 2025), whose text is Uzbek-only and missing |
| `lex-4737514/main/st-39` | SEZ raw materials for export production (no customs payments except clearance fees): since 1 Jun 2025 only under processing on the customs territory (`lex-7420301/main/p-12`, `lex-7452010/pril-1/p-3`); cite all three |
| `lex-1478438`, `lex-1583936` | 2009-2010 list of pharma raw materials exempt from import VAT, made under the old Tax Code art. 211; current Tax Code import exemptions (`lex-4674893/main/st-246`) have no such item |
| `lex-1856015/main/p-10` | Duty exemption for spare parts of installed technological equipment ended 1 Jan 2016 by its own date |
| `lex-1861873/pril-2` | 2011 export clearance fee rates replaced by the current fee table `lex-7357270/pril-1` |
| `lex-1517809` | One-off 2009 lease of two A-300-600R aircraft: duty exemption and 5-year temporary import (`main/p-2`, `p-3`), long over |
| `lex-2226589` | 2013 list of raw materials for veterinary drugs exempt from import VAT, made under the old Tax Code art. 211; current Tax Code art. 246 (`lex-4674893/main/st-246`) has no such item |
| `lex-2449067` | Korean grant project for «Единое окно» ran 2014-2016 (`main/p-1`); its customs, VAT and free handling exemptions (`p-4`, `p-6`) are bound to it, long over |
| `lex-3506753/main/p-9` | УП-5303 food import exemption list (`pril-1`) ended 1 Jan 2020 by its own date |
| `lex-3603204/main/p-6` | Accreditation Centre duty exemption ended 1 Apr 2021 by its own date |
| `lex-3103832/main/p-8`, `p-9` | Paper-blank cancellation and the «Лицензия» system overtaken by the Licensing Law `lex-5511900` (permits issued electronically, `st-20`, `st-28`) |
| `lex-3090662` | Off-hours export clearance fee in minimum wages (ПП-1604 annex 2); current fees `lex-7357270/pril-1` |
| `lex-2485767/pril-1/p-22`, `pril-10/p-21` | Wild plant and animal import/export permits "на бланках установленного образца" (2014) overtaken by electronic issue: `lex-5511900/main/st-20`, `st-28`, `lex-5871129/pril-1/p-28`, `p-30` (QR-code permit in the personal cabinet) |
| `lex-228518` | УП-1831 (1997) export benefits for producers with foreign investment: export-duty exemption falls under the "Basis for duty benefits" conflict; the no-prepayment right is not in current monitoring rules (`lex-4812424`) |
| `lex-3789823` | УП-5460 (2018) recognition of medicine registration from "high regulatory" countries (list to be approved, `main/p-2` в: no expertise) overtaken by `lex-7853907/pril-1/p-3` (2025, in force 26 Feb 2026): WHO Listed Authorities and Maturity Level 4; no lab tests or clinical trials, but specialised expertise still applies (`p-22`), 60 days (`p-19`) |
| `lex-4458723/pril-1/p-4` | 2019 rewrite of resolution № 547 p-2 (50% light transmission, 10/50 БРВ rates) overtaken by later amendments; current text `lex-3827326/main/p-2`; only item ж (15 USD fee for foreign tinted cars) still says the same |
| `lex-3905767/main/p-1` | УП-5366 (2018) cancelled the Cabinet permit and carrier deposit for alcohol and tobacco transit; for tobacco both are back from 1 Sep 2024 under УП-84 (`lex-7180781/main/p-1`, deposit procedure `pril-1/p-7` to `p-11`); alcohol transit not covered |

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
| Transit exit | `lex-451458` (status unknown) 5-day rule vs Code art. 120 limit; restated in 2024 by `lex-7180916/pril-9/p-1` (exit within 5 days unless the heavy-cargo permit sets another term) |
| Dangerous-goods transit permit deadline and term | `lex-31497` art. 11 (up to 90 days) vs `lex-249633/pril-3/p-17` (30 days) |
| Paid services at border crossings: who may provide them | `lex-2920911` (businesses and state institutions; status unknown) vs `lex-5170828/pril-1/p-2` (businesses only) |
| Wild-animal import/export permit review term | `lex-2485767/pril-10/p-36`, `p-44` (15, up to 30 working days) vs `lex-5871129/pril-70` item 8 (10, up to 20) |
| CITES permit fees | `lex-2485767/pril-15/p-24`, `p-32` (fee for review and for issue) vs `lex-5871129/pril-71` items 6-7, note 3 and `lex-2485767/pril-13` (application fee only; none for the permit on import or re-export) |
| Art-expertise certificate for craft exports | `lex-3718773/pril-1/p-3` (required) vs `lex-279301/pril-10` (folk-craft items of the last 50 years need no export certificate) |
| Customs inspection act storage | `lex-4294054/pril-1/p-38` (3 years from the year after) vs `lex-7816457/pril-1/p-96` (3 years from the day drawn up) |
| Interest on deferred import VAT | `lex-4730935/pril-1/p-13` (50% of the refinancing rate) vs Tax Code `lex-4674893/main/st-100` (full rate for deferrals on customs grounds) |
| Fee for fruit and textile export certificates | `lex-4602234/main/p-4`, `lex-4772487` (free, agency reimbursed) vs `lex-3540097/pril-11` item 7, `lex-4643161/pril-1/p-53`, `p-54` (applicant pays) |
| SEZ «Термез» area and term | `lex-4950933/main/p-1`, `p-3` (3,000 ha, 30 years) vs `lex-4763528/main/p-1` (80.6 ha) and `lex-7420301/main/p-3` (no time limits on SEZs) |
| E-commerce export value threshold | `lex-196032/pril-1/p-4` (up to 3,000 USD) vs `lex-2431706/main/p-3` (up to 5,000 USD) |
| Body that issues cultural-property export certificates | `lex-13906` st-5 (Ministry of Culture) vs `lex-279301`, `lex-5871129/pril-65` (Agency for Cultural Heritage) |
| Quarantine permit suspension on the holder's request | `lex-3540097/pril-5/p-29` (up to one month) vs `p-39` (up to six months) |
| Phytosanitary certificate deadline for exports | `lex-3403514/main/p-7` (1 working day) vs `lex-3540097/pril-9/p-13` (5 working days) |
| Export invoice prepayment and value adjustment | `lex-3403514/main/p-1` (100%, adjusted) vs `lex-4213594` (50%; p-8 not adjusted) |
| Body notified of retail jewellery trade | `lex-5511900/pril-3` item 3 (Государственная пробирная палата при Минфине; item 1 of the same table names the Инспекция государственного пробирного контроля при МЭФ) vs `lex-5877863/pril-5` (Государственная инспекция пробирного надзора при МЭФ) |
| Duty-free goods bought in «Термез» | `lex-5485658/pril-2/p-30` (allowance limits do not apply) vs `lex-6921780/main/p-2` (goods enter only after paying customs payments) |
| Prior information when a preliminary declaration was filed | `lex-5429990/part-17/p-11` item ж (not needed) vs `lex-5408754/pril-1/p-9` (declaration number given in it) |
| Lost certificate for carriage under customs seals | `lex-5756525/pril-15/p-53` (a copy is issued) vs Customs Code art. 233 (no duplicate, new certificate on general terms) |
| Conditional customs value deadlines | `lex-5740092/pril-1/p-16` (notify in 1 working day) vs Customs Code art. 321 (3 working days); `pril-1/p-8` counts 60 days from registration, `p-19` and art. 321 from release |
| Tariff quota allocation | `lex-5754389/pril-1/p-19` (best offer) vs `p-21` (past import volume) |
| Tinting rear side windows | `lex-3827326/main/p-2` items б, в (no permit for rear side windows; one fee for front and rear) vs `lex-5533443/main/p-4` (separate fee) and `lex-5533443/pril-1/p-5` (only rear windscreen exempt) |
| Transit delivery confirmation deadline | `lex-6334883/pril-2`, `pril-1/p-21` (system confirms within 30 minutes after fees paid) vs Customs Code art. 226, `lex-3844565/pril-1/p-7`, `lex-5592820/part-5/p-7` (3 hours from notification) |
| Basis for duty benefits | Customs Code art. 296 (Code, other laws, President's decisions) vs УП-101 `lex-5947782/main/p-9` item г (only laws, since 1 Jul 2022) |
| When a licence application counts | Law `lex-5511900/main/st-25` (on receipt; permits `lex-5871129/pril-1/p-4` agree) vs `lex-5870217/pril-1/p-4` (after hours: next working day) |
| Tax-free refund deadline | `lex-6278382/pril-1/p-4` (apply to the operator within 3 months) vs `pril-2` stage 1 (register receipts in the app within 10 calendar days) |
| Veterinary import permit timing | `lex-6427764/pril-1/p-58` (18 working days) vs scheme `pril-14` (about 15); `pril-1/p-7` (valid for the calendar year of application) vs `lex-5871129/pril-60` item 11 (until 31 Dec of the year of issue) |
| Storage price in customs-body warehouses run by «Божхона-сервис» | `lex-6283435/main/p-3`, `p-4` (institution sets fees with the Committee's consent) vs `lex-7357270/pril-1` item 4 (fixed customs fee: 3% of БРВ per tonne per day for 10 days, then 4%) |
| Allowed weighing error for heavy trucks | `lex-5871129/pril-25` item 12 note II and `lex-7180916/part-10/p-15` (2%) vs `lex-7180916/pril-9/p-5` (5% up to 5 km/h, 10% above) |
| Deadline to challenge customs audit results | `lex-7816457/pril-7/p-67` (30 days from receiving the act) vs Customs Code art. 409² (one month from learning of the violation) |
| Processing permit term | `lex-7711036/pril-1/p-18` (at most two years) vs Customs Code art. 75 (extension up to five years for regular operations) |
| Software export through online stores | `lex-2315578/pril-1/p-4` (registered developers: up to 5,000 USD without ЕЭИСВО entry) vs `lex-4812424/pril-1/p-17` (invoice in ЕЭИСВО and 100% payment received first) |
| Timber import duty exemption | `lex-245313/main/p-1`, `pril-1` (Cabinet resolution 2003: legal entities exempt for 4403-4413) vs Customs Code art. 296 (benefits only by Code, laws, President's decisions) and tariff `lex-3802366/pril-1` (4411, 4412 at 10%) |
| Issuer of the industrial-explosives use permit | `lex-5511900/pril-2` item 77 (Государственный комитет промышленной безопасности) vs `lex-5871129/pril-66` item 5 (Инспекция по контролю в горнорудной промышленности и геологии) |
| Interest on 120-day deferrals for textile exporters and SEZ participants | `lex-5617900/main/p-2`, `lex-5633655/main/p-1`, `lex-4730935/pril-1/p-13` second paragraph (no interest) vs Tax Code `lex-4674893/main/st-100` (full rate on customs grounds, VAT part); term and no-security parts are safe (Customs Code art. 329 last part) |

## Gaps and defects

- `lex-5936141` cut off after `main/p-5`, some пункты missing. Customs Code art. 331 may be cut off.
- `lex-7357270` (fees 2025) has status unknown; its text is merged into `lex-6334883/main/p-3`.
- `lex-4966540` p-29 refers to a paragraph that does not match p-26.
- No fee for an inspection-complex scan anywhere in the corpus.
- `lex-4812424/pril-1/p-24¹` is referred to but missing from the corpus (repealed by `lex-7387486/pril-1/p-24`; dangling reference in `p-27`).
- Vehicle disinfection at the border: treatment in `lex-6427764/pril-1/p-67`, `p-83`, the goods owner pays (`p-31`), but no tariff anywhere.
- `lex-3470834` (УП-5215) has no `main/p-2` or `main/p-5` in the corpus, so export-contract registration cannot be fully answered; contracts are now entered into ЕЭИСВО by the business (`lex-4812424/main/p-1`, amended by `lex-7387486`).
- `lex-3500042/pril-1` footnote read literally allows list C ozone-depleting substances only used or recycled, while the quota table (`pril-3`) and permit form (`lex-5871129/pril-51`) show new HCFC-22 imported under quota.
- SEZ directorates: 2017 charters (state unitary enterprise) replaced by the SEZ Law `lex-4737514/main/st-24` (2020, state institution, other functions).
- Duty-free personal property of foreign staff: `lex-4664144/main/st-54` and Customs Code art. 297 p-10 cover contracts with a foreign investor only; staff of enterprises with foreign investment (СП) are not mentioned.
- `lex-4784923/pril-6/p-69` charges storage on annulment for goods "в том числе вывезенных"; Customs Code art. 177 says "выпущенных". The Code governs.
- `lex-4784923/pril-11/p-65` (duty-free shop) has the same "вывезенных" wording; `pril-11/p-64` sets no term for moving goods out of a liquidated shop, Customs Code art. 177 gives 15 calendar days.
- Status unknown but nothing newer in the corpus overrides them, treated as current: `lex-462045` (excise stamps, basis of in-force `lex-7182993`, whose new procedure is Uzbek-only and missing), `lex-4733026` (amending and cancelling ГТД), `lex-4806558`, `lex-4908422`, `lex-4912190`, `lex-210545` (УП-1930, 1998: import payment guarantees only by the Ministry of Finance and authorised banks).
- «Термез» centre directorate (`lex-5485658` p-14, p-36) abolished by `lex-6921780/main/p-3`.
- No procedure for extending the 90-day full-declaration deadline for pipeline goods (Customs Code art. 171, `lex-5364351/pril-1/p-21`).
- `lex-5131865/pril-1` amended by `lex-5445287/main/p-2`, whose annex is Uzbek-only; current wording cannot be checked (`lex-5445287/pril-1` restates the "new, not over 3 years" rule).
- No tariff for fumigation of vehicles, for plant-quarantine lab expertise of samples (`lex-5235143/main/p-3` leaves prices to the Inspection), or for connecting to the marking system (only 68 sum per code, `lex-5205248/main/p-3`).
- `lex-5205248/pril-2/p-42` refers to a deadline "set in p-41", but p-41 states none.
- `lex-4975572`: currency operations rules (`pril-1`) are Uzbek-only and missing.
- `lex-3844565/pril-1/p-15` and `lex-5592820/part-5/p-15` (status unknown) carry nearly the same electronic-declaration text.
- `lex-5131865` names the expertise Centre "при Министерстве экономического развития и сокращения бедности" (old ministry name); `lex-7420301/main/p-18` (2025) still refers to the Centre.
- `lex-7308091` merges several amended пункты into one ID: new p-21 and p-22 of `lex-5293781` sit under `part-6/p-16` and `part-6/p-22`.
- Reimport from «Термез» (`lex-5485658/pril-2/p-32`, "без применения таможенных платежей"): Customs Code art. 111 with art. 105 and art. 58 (last parts) require export exemptions or refunds to be paid back; the Code governs. `lex-6921780/main/p-2` covers purchases in the centre only.
- Food-alcohol import permit cancelled by `lex-1861873/pril-1` item 14, but `lex-759479/main/p-1` (КМ № 213, 1998, status unknown; still cited in 2018 by `lex-3676962/pril-1` item 8) bans ethyl alcohol import except transit. The cancelled permit rested on КМ № 275 (2 Jul 1998, after the ban, not in the corpus): ethyl alcohol import is unresolved; write no item on it.
- Air Code `lex-55599` names the «Авиационная администрация»; no act in the corpus renames it.
- Customs Code art. 278-280 (customs broker chapter) missing from the corpus; numbering jumps from 277 to 281.
- No paid fast track for preliminary decisions on customs payments (10 working days; review free under `lex-5796669/pril-1/p-21`, but adopting the decision costs 75% of БРВ, `lex-7357270/pril-1` item 6, `lex-5796669/pril-1/p-23`); no rule on who pays for, or how long, a sample sent to the WCO (Customs Code art. 371).
- No priority right for a former owner to buy back goods confiscated by customs (`lex-1498818`, `lex-6627549`, Customs Code, `lex-97661`).
- Customs lab tariff `lex-7680389` has no item for nicotine products; `lex-5870217` activity passports are Uzbek-only.
- `lex-6201435/main/p-2` (Cabinet resolution, Sep 2022) grants duty exemptions to 1 Jan 2028 after УП-101 limited new benefits to laws; it implements УП-55 (Jan 2022), so treated as valid. Falls under the "Basis for duty benefits" conflict.
- Import VAT deferral for IFI-funded projects: `lex-6446399/pril-1/p-6` (120 days, no interest) vs Tax Code art. 100 (interest on customs-ground deferrals); depends on the deferral ground. Loans re-lent through commercial banks lost their benefits (`lex-5947782/main/p-9` item а).
- No dimensions of the new excise stamps (`lex-6546605`, `lex-462045`).
- `lex-337775` (resolution № 318, certification to standards) carries the same text as `lex-7080176/part-26` (2024 rewrite); cite both.
- Serial certificate covering products from the tested samples' production date exists only for technical-regulation certification (`lex-7080176/pril-1/p-44`), not for standards (part-26, `lex-337775`).
- `lex-6832899` (chemical storage, status unknown) already reflects the 2025 amendment `lex-7607688/pril-2/p-2`; cite both.
- `lex-5871129/pril-25` item 7 rewritten by `lex-7180916/part-10/p-15` into local (а) and foreign carriers; both parts are in p-15 (foreign item б split across fragments), and the corpus copy of pril-25 still shows the old single rate, so cite p-15.
- `lex-7180916` (КМ № 710, 28.10.2024) has status unknown and no dates; several пункты are Uzbek-only duplicates; `pril-8` is really приложение № 2, `pril-9` приложение № 3.
- No rule on import VAT for interactive kiosks imported duty-free under `lex-7719581/main/p-6` item б, unless their HS code is on the Tax Code art. 246 p-6 list `lex-5445287/pril-1` (item 450, HS 8471 50 000 0, covers servers and storage; new equipment only, `lex-5131865/main/p-4`).
- Sulphur export duty starts 20 Apr 2025 under УП-67 (`lex-7483820/main/p-17`), later and more specific than the 1 Jul 2025 note in `lex-7432084/pril-1`.
- Appeals Council (`lex-7653000`, 2025) gives only recommendatory conclusions the customs head may reject (`pril-1/p-23`); `lex-7556615/pril-1/p-46` sends benefit-decision disputes to it, while the binding route is the customs appeal commission (Customs Code art. 409⁵, 409⁶).
- `lex-3326423` (УП-5177, 2017, status unknown) `main/p-3`: state duties, fees and other obligatory payments only in national currency; read as covering fines, so "pay a fine in dollars?" is not type F.
- Monitoring Положение `lex-7904841/pril-1/p-3` excludes measures granted "на основании международных договоров" but does not say whether Customs Code art. 297 p-8 (IFI-funded projects under treaties) falls under it; `pril-3` item 12 lists customs benefits as monitored.
- Administrative Code `lex-97661/main/st-227²⁰` and `st-227²⁵` part 1 each exclude the other; st-227²⁰ is the specific rule for commercial goods passed off as personal. Several offences heard by one body: one penalty within the strictest sanction (`st-34` part 2).
- Status unknown, nothing newer in the corpus overrides them, treated as current: `lex-2135967` (laser pointer import ban, 2013), `lex-2619560` (energy class on imported household appliances, 2015).
- `lex-2315578`: the National Registry of software developers appears in no other corpus document; `pril-1/p-8` (notify the bank of removal) serves the `p-4` regime under the "Software export through online stores" conflict.
- `lex-2222067` (consumer goods list): its effects (footnote *) rest on 2002 acts not in the corpus; footnote ** names ОАО «Узбекэкспертиза» (АО in `lex-3993006/pril-2`, 2018).
- `lex-2166788` (КМ № 127, 2013, state-language marking, status unknown): treated as current; p-5 restates the energy-class marking rule of `lex-2619560`.
- `lex-3403514/main/p-2` third paragraph (wine and cognac export declaration within 3 hours of the permit) restated verbatim by `lex-6951640/pril-1/p-5` (2024); cite both. The sentence opens with "в случае выявления признаков нарушения", so the permit and the 3 hours apply only then. No act in the corpus names the body or fee for that export permit.
- No review term for appeals to the Agency's Appeals Council on certification decisions (`lex-337775/pril-1/p-97` to `p-99`, `lex-7080176` part-26 and annexes 2-4).
- No deadline to install or commission equipment imported duty-free by SEZ participants (`lex-3160012/pril-5`, SEZ Law `lex-4737514`, Customs Code).
- `lex-2485767/pril-10` names Госкомприроды as the wild-animal import/export permit body; the current passport `lex-5871129/pril-70` names the Экологический комитет and adds a fee for issuing the export permit (item 7).
- No minimum insurance or guarantee amount for transit of special goods (`lex-31497/main/st-8`, `lex-249633/pril-3/p-8`): only the form (policy, bank guarantee).
- No fee, deadline or procedure for IMEI registration of imported phones: `lex-4015720` only sets up the system and its operator.
- `lex-3791925` (КМ № 463, 2018) per-item norms (phones, appliances) are not repealed by `lex-7484114` (2025), whose `pril-1` lists only alcohol, tobacco, perfume and supplements; 463's footnotes point to the ПП-3512 value limits, now `lex-7484114/main/p-1`.
- No personal-import allowance for medicines with potent substances (pregabalin, gabapentin): `lex-4532171/pril-1` gives only criminal "крупный размер" thresholds; no act ties them to customs control.
- No nominal price of excise stamps and no deadline for issuing them to importers: `lex-462045/pril-1/p-8`, `p-9`, `p-14` give only "по номинальной стоимости" and refer to an instruction; its 2024 replacement (`lex-7182993/main/p-1`) is Uzbek-only and missing.
- No review term or fee for the ecology body's conclusion on destroying goods (Customs Code art. 122, 124); `lex-7683236/main/p-3` (2025) only orders the procedure to be drafted.
- `lex-818472` (КМ № 194, 1998, leasing, status unknown): export lease is temporary export for the lease term (`pril-1/p-9`); Customs Code art. 39 sets 2 years, extended for leasing to the contract term; cite both. Contract registration in the ГТК (`p-2`) and the 20-day payment rule (`p-3`) are not in the Code: do not use.
- `lex-837838` (КМ № 331, 1998, status unknown, body names updated after 2021): `main/p-2` sanitary-hygienic conclusion as a condition for import release of alcohol and tobacco. Unresolved, write no item on it: the sanitary-conclusion list `lex-5249376/pril-1` (2021) leaves out 2203-2208 and the 2025 regulation `lex-7840540/pril-1/p-2` issues conclusions only for that list; alcohol needs a conformity certificate (`lex-7080176/pril-31/p-3`, `lex-6472104/main/st-32`).
- `lex-5870217/pril-1/p-58`, `p-54` (on-site licence check only by agreement with the Business Ombudsman) are narrower than the Law `lex-5511900/main/st-51` (agreement or notification); the Law governs, cite both.
- `lex-5870217` (КМ № 80) scope is set by Uzbek-only passports; the international road-freight licence sits in its own conformity schedule (`pril-4` item 2) and under the separate КМ № 636 (2019) regulation, amended by `lex-5877863/pril-36/p-25`, not in the corpus: do not apply КМ № 80 to it. "Evasion of an on-site check leads to suspension" is only in КМ № 80 `pril-1/p-59`, not in Law `lex-5511900/main/st-32`.
- `lex-7080176/pril-20/p-47`: unclear whether the six months bar only delisting or also import; `p-48`, `p-51`, `p-52` let the business apply to resume import after conformity is confirmed.
- `lex-6337000/pril-1` lists 0302 99 000 1-9 directly under whole fish "прочая", with no offal subheading (in HS 2022, 0302 99 is edible fish offal). No item should treat 0302 99 as whole fish.
- `lex-6217301/main/p-1` (УП-228, 2022): export shortfall up to 5% of shipped value per contract is not overdue receivables and draws no fine; not written into `lex-4812424/pril-1/p-27`, nothing in the corpus repeals it, treated as current.
- Open, for attorney review: dev item s2-a17 (F, seed `lex-3765553/main/p-2`) says the corpus sets no term for the Centre's expertise of a benefit list. The same ГУП «Центр комплексной экспертизы проектов и импортных контрактов» has a 20-day term in `lex-5131865/pril-1/p-8`, but for expertise on adding technological equipment to the duty and VAT benefit list, on a company's application; the seed's expertise covers benefit lists in draft acts. Decide: keep as F, reword the question to the draft-act case, or change it to answered with `p-8`.
