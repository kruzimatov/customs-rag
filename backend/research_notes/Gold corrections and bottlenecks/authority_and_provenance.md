# Gold authority and provenance review

Scope: read-only review of the seven seed-to-final-authority handoffs, the two uses of the inferred `lex-6201435/main/p-1` boundary, and the two unreconstructable final rows named in the integrity audit. “Mechanical confidence” concerns whether the stored artifacts and citation IDs form a reproducible chain. “Legal confidence” concerns whether the cited local legal text entails the retained result. It is not a human legal opinion.

## Seed-to-final authority handoffs

### Takeaway

Six final authority sets should be kept without the seed act because they answer a more specific, later, or directly applicable rule than the seed. `dev:s2-a17` should be corrected for citation completeness, not rejected: its final provision supplies the twenty-day result, but the immediately preceding definition provision should accompany it. `dev:s2-a16` remains legally plausible but has only medium legal confidence because one rate source is locally marked `unknown`.

### Cited findings

| Record | Seed to final authority relationship and disposition | Seed needed with final? | Mechanical confidence | Legal confidence |
| --- | --- | --- | --- | --- |
| `dev:s2-a16` | **Keep**, subject to currentness confirmation. The seed establishes the former 90-day conditional-exemption frame. Customs Code art. 159 supplies the present over-90-day consequence, and the 2022 transit resolution as amended by the 2025 rates resolution supplies the one-BRV daily charge and cap. The final citations therefore answer the retained result more completely than the seed. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:70>); [Customs Code](https://lex.uz/docs/2876352); [Resolution 737](http://lex.uz/docs/6334883); [Resolution 55](http://lex.uz/docs/7357270) | No. The seed does not establish the amount, cap, or storage consequence. | High | Medium: `lex-7357270` is locally `unknown`, although its amendment text is reproduced in the local corpus and in Resolution 737. |
| `dev:s2-a17` | **Correct**, retaining the final act but adding `lex-5131865/pril-1/p-2`. Point 8 directly supplies the twenty-day examination period, while point 2 defines the Centre and connects that period to the list-examination process. The seed gives the general list-and-positive-conclusion mechanism, but not the duration. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:110>); [Resolution 48](https://lex.uz/docs/5131865); [seed act](https://lex.uz/docs/3765553) | No, once final act point 2 is added. | High | Medium: the locally stored status of `lex-5131865` is `unknown`; the text supports the duration but needs currentness confirmation. |
| `dev:s1-b12` | **Keep** the 2022 authority. The seed exemption ended on 1 January 2022. The final act independently extends the qualifying pharmaceutical duty exemption to 1 January 2028, identifies pharmacy preparation as a qualifying purpose, and points to Annex 1. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:148>); [audit log correction](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/LOG.md:687>); [Resolution 519](https://lex.uz/docs/6201435) | No. The seed is obsolete for the retained result. | High after the boundary verification below | Medium-high: local and official text support duty, not all customs payments, and the retained answer preserves that limitation. |
| `dev:s3-b11` | **Keep** the final citation only. The 2017 seed merely says the Directorate may undertake other lawful activities. The later SEZ Law art. 24 directly enumerates the services, powers, limits, and organisational status used by the final answer. The stored review records this as a replacement of the older charter. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:151>); [SEZ Law](https://lex.uz/docs/4737514) | No. | High | High for the listed functions, subject to ordinary fact-specific application. |
| `dev:s2-b18` | **Keep** the final citation only. The seed defines a service provider for the water and beverage marking regime; final point 97 is the provision that says payment is for services actually rendered at the contractual amount. It answers the price question, whereas the seed does not. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:161>); [marking rules](http://lex.uz/docs/5205248); [seed act](http://lex.uz/docs/6266709) | No, unless a future answer needs the definition of service provider. | High | High for the absence of a fixed statutory price in the cited provision. |
| `dev:s2-d19` | **Keep** the corrected final authority only. The seed is an import-tariff table and cannot answer an export-duty result. The final Presidential Decree introduces export duties from 1 July 2025 and its Annex 1 sets the 4101, 4102, and 4103 rates. The stored review additionally records repeal of the prior hide-export provisions. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:196>); [review record](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/reviewed/batch-02d.jsonl:19>); [Presidential Decree UP-47](https://lex.uz/docs/7432084) | No. It is the wrong legal domain. | High | High for the stated tariff rows and start date. |
| `test:s3-h14` | **Keep** the final citations only. The seed states a 180-day rule, while final `lex-4812424/pril-1/p-23`, as amended through `lex-7387486/pril-1/p-1`, explicitly covers the alternative storage, free-zone, and processing regimes used in the retained result. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/test.jsonl:74>); [monitoring resolution](https://lex.uz/docs/4812424); [2025 amendment](http://lex.uz/docs/7387486) | No. The final pair is more complete for the retained rule. | High | Medium-high: the amendment is cited as a broad point rather than a smaller subparagraph, but the local text contains the relevant replacement of point 23. |

### Inferences

- A disjoint seed is not itself a defect here. In five cases the final act either replaces an expired or less-specific source, or supplies the operative amount, period, or tariff. The stored reviewer rationale confirms the replacement in `dev:s1-b12`, `dev:s3-b11`, and `dev:s2-d19`. [Gold audit queue](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full%20RAG%20system%20audit/gold_integrity_audit.md:123>)
- The only authority correction warranted from the available text is `dev:s2-a17`: add the final act’s definition/linkage provision, not the seed act. This makes the named Centre and twenty-day rule self-contained.

### Gaps

- The local status fields are not a currentness certification for `lex-7357270` or `lex-5131865`. A lawyer or source-refresh process should verify their force at the benchmark’s reference date before representing `dev:s2-a16` or `dev:s2-a17` as current-law gold.
- This review does not resolve legal questions outside the cited scope, including eligibility facts and later amendments not represented in the local snapshot.

## Inferred chunk boundary

### Takeaway

Keep both records. The local ingestion assigned `lex-6201435/main/p-1` as inferred because the source extraction began its numbered provisions at point 2, but the official Lex text expressly labels the same substantive passage as point 1. The boundary is therefore legally accurate and sufficient for the two labels, although the corpus metadata should be repaired in a separate non-gold maintenance change.

### Cited findings

| Record | Citations and finding | Mechanical confidence | Legal confidence | Disposition |
| --- | --- | --- | --- | --- |
| `dev:s1-b12` | `lex-6201435/main/p-1`, `lex-6201435/main/p-2`, `lex-6201435/pril-1`. The official text labels the exemption statement as point 1 and the annex adoption as point 2. It expressly covers qualifying pharmacy preparation through 1 January 2028. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/dev.jsonl:148>); [official point 1 and point 2](https://lex.uz/docs/6201435) | Medium in the stored corpus, high after the official-page check | Medium-high | Keep. |
| `val:s3-k02` | `lex-6201435/main/p-1`, `lex-6201435/main/p-2`, `lex-6201435/pril-1`. Point 1 supplies the end date and qualifying own-use context; point 2 makes Annex 1 operative; Annex 1 contains the cited blister-film material. [Final row](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/val.jsonl:12>); [official Resolution 519](https://lex.uz/docs/6201435) | Medium in the stored corpus, high after the official-page check | High for the stated date and listed material | Keep. |

### Inferences

- The parser marks a first provision as inferred when its first detected numbered provision is 2, then emits the preceding material as `p-1`. [Chunker implementation](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/ingest/chunker.py:182>) The local Markdown for Resolution 519 omits the numeral before the first operative paragraph, while the official source renders `1.` before that passage. [Local source snapshot](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/md_files/Божхона_божларидан_озод_қилинадиган_технологик_ва_лаборатория_ускуналари_уларнинг_бутловчи_ва_эҳтиёт_қисмлари_шунингдек_хом_ашё_ва_.md:16>); [official source](https://lex.uz/docs/6201435)
- The inferred flag is a parser-provenance warning, not evidence that these two final citations point to invented law. The exact passage, its official number, its expiry, and its annex linkage are all independently verifiable.

### Gaps

- The corpus snapshot is not immutable evidence of the official page’s version history. The official page has later amendments, so a future corpus refresh should preserve a retrieval timestamp or text hash beside the chunk. That is a corpus-provenance repair, not a reason to quarantine either gold label now.

## Unreconstructable provenance rows

### Takeaway

Both final labels are independently supported by local legal text, but neither row is fully reproducible from its raw, judge, and reviewer artifacts. Quarantine both from any provenance-sensitive certification until the absent post-review citation decision is recorded or the final citations are restored to the chain-consistent set. This is a mechanical quarantine, not a finding that the legal outcomes are false.

### Cited findings

| Record | Citations and stored discrepancy | Missing artifact | Independent support and recommended repair | Mechanical confidence | Legal confidence |
| --- | --- | --- | --- | --- |
| `test:s4-c11` | Final citations: `lex-3470725/main/p-2`, `lex-4812424/pril-1/p-18`, `lex-4812424/pril-1/p-6`. Raw and judge retain only the first two, and reviewer decision is `keep` with no changes. [Raw](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/raw/batch-04c.jsonl:8>); [judge](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/judged/batch-04c.jsonl:8>); [review](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/reviewed/batch-04c.jsonl:8>); [final](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/final/batch-04c.jsonl:7>) | An authorised post-review citation-change record adding `lex-4812424/pril-1/p-6`, including actor, reason, and finalization input. | The original two citations already support the retained rule, and point 6 independently repeats the invoice and advance-payment condition. The outcome is legally supportable, but either preserve the missing decision or restore the two-citation chain-consistent final row. [Decree PP-3351](https://lex.uz/docs/3470725); [monitoring resolution](https://lex.uz/docs/4812424) | Low until repaired | High for the retained conclusion and citations. |
| `test:s4-c12` | Final citations: `lex-3506753/main/p-1`, `lex-4674893/main/st-75`, `lex-3765553/main/p-2`. Raw has only the first; judge adds art. 75; reviewer changes only the answer and records no citation change. [Raw](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/raw/batch-04c.jsonl:9>); [judge](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/judged/batch-04c.jsonl:9>); [review](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/reviewed/batch-04c.jsonl:9>); [final](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/eval/golden/final/batch-04c.jsonl:8>) | An authorised post-review citation-change record adding `lex-3765553/main/p-2`, or a documented finalization rule that did so. | The first two final citations independently support the label: the food-import decree cancels individual customs and tax benefits and bars Cabinet decisions; Tax Code art. 75 says tax benefits are supplied by the Code and cannot be individual. Point 2 of `lex-3765553` is legally relevant to the Cabinet/President distinction, but is redundant for this outcome and was not authorized in the stored chain. Safest repair: remove it unless the missing decision is found. [food-security decree](https://lex.uz/docs/3506753); [Tax Code](https://lex.uz/docs/4674893); [benefits framework](https://lex.uz/docs/3765553) | Low until repaired | High for the retained conclusion from the first two citations; medium for treating the uncaptured third citation as an authorized part of gold. |

### Inferences

- The missing objects are not source text, raw output, a judge result, or a reviewer result. All four exist. What is missing is the authorization and provenance of a citation mutation after the recorded reviewer stage. The integrity audit independently found exactly these two non-reconstructable rows. [Integrity audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full%20RAG%20system%20audit/gold_integrity_audit.md:42>)
- Legal support and provenance support answer different questions. The source text permits retaining the underlying labels after a citation-chain repair, but it cannot prove that the unrecorded finalization action was authorized.

### Gaps

- No stored artifact identifies who added the final third citation for either record, when it was added, or why. A data steward must locate an external revision log or formally choose the chain-consistent repair before these rows can be called fully reproducible.
- No human-attorney review record is present. The stored reviewer is an agent workflow artifact, so the legal-confidence ratings above do not substitute for legal sign-off. [Integrity audit](</Users/xayrullorozimatov/Desktop/Projects/customs-rag/research_notes/Full%20RAG%20system%20audit/gold_integrity_audit.md:45>)
