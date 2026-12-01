# Gold source currency review

## What is the legal status and controlling authority for `test:s3-i14` / `lex-5788310`?

### Takeaway

`lex-5788310` is correctly marked `repealed` in the local corpus. The official Lex page states that Cabinet of Ministers Resolution No. 767 lost force on 8 February 2026 under Cabinet of Ministers Resolution No. 700. Resolution No. 700 itself approves the replacement Regulation on international postal and courier consignments in its Appendix 3. No gold-citation correction is supported for `test:s3-i14`: it is an F item with no final citations, and its stored final answer already identifies Resolution No. 700 as the replacement. This review does not reproduce or quote the test question text.

### Cited Findings

- The local `documents` record identifies `lex-5788310` as Cabinet of Ministers Resolution No. 767 of 21 December 2021 and already gives it status `repealed`. [Local documents metadata](../../md_files/%D0%A5%D0%B0%D0%BB%D2%9B%D0%B0%D1%80%D0%BE_%D0%BF%D0%BE%D1%87%D1%82%D0%B0_%D0%B2%D0%B0_%D0%BA%D1%83%D1%80%D1%8C%D0%B5%D1%80%D0%BB%D0%B8%D0%BA_%D0%B6%D1%9E%D0%BD%D0%B0%D1%82%D0%BC%D0%B0%D0%BB%D0%B0%D1%80%D0%B8%D0%BD%D0%B8_%D0%B1%D0%BE%D0%B6%D1%85%D0%BE%D0%BD%D0%B0_%D0%BD%D0%B0%D0%B7%D0%BE%D1%80%D0%B0%D1%82%D0%B8_%D0%B2%D0%B0_%D1%80%D0%B0%D1%81%D0%BC%D0%B8%D0%B9%D0%BB%D0%B0%D1%88%D1%82%D0%B8%D1%80%D1%83%D0%B2%D0%B8%D0%B4%D0%B0%D0%BD_%D1%9E%D1%82%D0%BA%D0%B0%D0%B7%D0%B8%D1%88_%D1%82%D0%B0%D1%80%D1%82%D0%B8%D0%B1%D0%B8_%D1%82%D1%9E%D2%93%D1%80%D0%B8%D1%81%D0%B8%D0%B4%D0%B0%D0%B3%D0%B8_%D0%BD%D0%B8%D0%B7%D0%BE%D0%BC%D0%BD%D0%B8_%D1%82%D0%B0%D1%81%D0%B4%D0%B8%D2%9B%D0%BB%D0%B0%D1%88_%D2%B3%D0%B0%D2%9B%D0%B8%D0%B4%D0%B0.md)
- The official Lex page for No. 767 displays the repeal notice: the document lost force on 8 February 2026 under Cabinet of Ministers Resolution No. 700 of 6 November 2025. [Official Lex record for No. 767](https://lex.uz/docs/5788310)
- Official Lex Resolution No. 700 approves a Regulation titled “On the procedure for customs control and clearance of international postal and courier consignments” in Appendix 3. Its paragraph 1 states that the Regulation governs incoming, outgoing, and transit consignments. [Official Lex record for No. 700](https://lex.uz/docs/7816457)
- The final dataset record for `test:s3-i14` is type F, has an empty `citations` list, and already says that No. 767 was replaced by No. 700 from 8 February 2026. [Final batch record](../../eval/golden/final/batch-03i.jsonl)

### Inferences

- The controlling instrument for the procedure formerly covered by `lex-5788310` is `lex-7816457`, Appendix 3, not the repealed No. 767. Confidence: high.
- This is a source-currency correction only if an operational record still treats No. 767 as active. The gold item has no citation to replace and already describes the replacement, so no gold citation, expected-status, or reference-answer change is justified by this status finding alone. Confidence: high.

### Gaps

- This label-only review did not assess whether the exact substantive proposition of the F item is still absent from all current postal rules. Such a conclusion would require a separate, provision-level review of No. 700 and other potentially applicable postal instruments.

## Can the official record resolve each locally `unknown` source?

### Takeaway

Yes, conservatively for source status. Each of the 38 locally `unknown` documents has a current official Lex record and, on direct inspection on 27 November 2026, none carries Lex's “document lost force” status banner. The defensible normalization is `unknown` to `in_force` for corpus metadata, not a conclusion that every historical sentence in each local Markdown extraction is unamended or controlling for every fact pattern.

### Cited Findings

The table records the official result and the conservative proposal for every source named `unknown` in the audit. “No repeal banner” means that the current official Lex page did not display the status banner used by Lex for repealed documents, illustrated by the No. 767 page above. The direct Lex page is the evidence URL for each row.

| Source | Official result on 2026-11-27 | Evidence | Confidence | Exact recommended action |
| --- | --- | --- | --- | --- |
| `lex-13906` | No repeal banner | [Lex](https://lex.uz/docs/13906) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-210545` | No repeal banner | [Lex](https://lex.uz/docs/210545) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-2135967` | No repeal banner | [Lex](https://lex.uz/docs/2135967) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-2166788` | No repeal banner | [Lex](https://lex.uz/docs/2166788) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-2431706` | No repeal banner | [Lex](https://lex.uz/docs/2431706) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-2459163` | No repeal banner | [Lex](https://lex.uz/docs/2459163) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-246698` | No repeal banner | [Lex](https://lex.uz/docs/246698) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-2619560` | No repeal banner | [Lex](https://lex.uz/docs/2619560) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-279301` | No repeal banner | [Lex](https://lex.uz/docs/279301) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-2920911` | No repeal banner | [Lex](https://lex.uz/docs/2920911) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-297255` | No repeal banner | [Lex](https://lex.uz/docs/297255) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-3326423` | No repeal banner | [Lex](https://lex.uz/docs/3326423) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-3403514` | No repeal banner | [Lex](https://lex.uz/docs/3403514) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-451458` | No repeal banner | [Lex](https://lex.uz/docs/451458) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-462045` | No repeal banner | [Lex](https://lex.uz/docs/462045) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-4733026` | No repeal banner | [Lex](https://lex.uz/docs/4733026) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-4806558` | No repeal banner | [Lex](https://lex.uz/docs/4806558) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-4908422` | No repeal banner | [Lex](https://lex.uz/docs/4908422) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-4911947` | No repeal banner | [Lex](https://lex.uz/docs/4911947) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-4912190` | No repeal banner | [Lex](https://lex.uz/docs/4912190) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-4912261` | No repeal banner | [Lex](https://lex.uz/docs/4912261) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5131865` | No repeal banner | [Lex](https://lex.uz/docs/5131865) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5179158` | No repeal banner | [Lex](https://lex.uz/docs/5179158) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5308718` | No repeal banner | [Lex](https://lex.uz/docs/5308718) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5450866` | No repeal banner | [Lex](https://lex.uz/docs/5450866) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5485658` | No repeal banner | [Lex](https://lex.uz/docs/5485658) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5592820` | No repeal banner | [Lex](https://lex.uz/docs/5592820) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5670118` | No repeal banner | [Lex](https://lex.uz/docs/5670118) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5740092` | No repeal banner | [Lex](https://lex.uz/docs/5740092) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5796669` | No repeal banner | [Lex](https://lex.uz/docs/5796669) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5801144` | No repeal banner | [Lex](https://lex.uz/docs/5801144) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5877863` | No repeal banner | [Lex](https://lex.uz/docs/5877863) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-5936145` | No repeal banner | [Lex](https://lex.uz/docs/5936145) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-6524632` | No repeal banner | [Lex](https://lex.uz/docs/6524632) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-6832899` | No repeal banner | [Lex](https://lex.uz/docs/6832899) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-7180916` | No repeal banner | [Lex](https://lex.uz/docs/7180916) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-7357270` | No repeal banner | [Lex](https://lex.uz/docs/7357270) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |
| `lex-818472` | No repeal banner | [Lex](https://lex.uz/docs/818472) | High | Corpus metadata only: `unknown` to `in_force`; do not change gold. |

The audit identifies the 38 sources above as the complete locally `unknown` queue, so no additional unknown source is proposed for a correction here. [Gold integrity audit](../Full%20RAG%20system%20audit/gold_integrity_audit.md)

### Inferences

- The local `unknown` values are metadata failures. The corpus parser maps only a small set of Russian and Uzbek status header spellings, while the stored headers for these files did not yield one of those values. [Chunker status mapping](../../ingest/chunker.py)
- Current official Lex pages support a corpus-level `in_force` normalization for these 38 documents. They do not, by themselves, show that every local text extraction contains the latest wording of every amended provision. Confidence: high for document status, not assessed for text freshness.
- There is no official evidence in this review that any of the 38 unknown-source gold references has been repealed or needs replacement by a different citation. Confidence: high.

### Gaps

- A document can remain in force while a specific cited paragraph has changed. This status review did not perform a line-by-line comparison of every cited local chunk against the live consolidated Lex text, so it makes no proposition-level currency finding.
- The official Lex status interface provides a clear repeal banner for No. 767. For the 38 current pages, the positive conclusion is based on the absence of that official repeal banner and the availability of the consolidated current record, not on a separately displayed “in force” banner.

## Which findings require gold changes, and what remains unchanged?

### Takeaway

No source-status finding clearly requires a gold citation, expected-status, or answer correction. The only confirmed repeal is already correctly represented in corpus metadata and is already described as replaced in the affected F-item answer. The 38 unknown labels should be corrected only in corpus metadata after normal change control. Leave every gold row unchanged on this evidence alone.

### Cited Findings

| Scope | Evidence-backed finding | Confidence | Exact recommended action |
| --- | --- | --- | --- |
| `lex-5788310` document metadata | Local status is already `repealed`; official Lex confirms repeal on 2026-02-08. [Local metadata](../../md_files/%D0%A5%D0%B0%D0%BB%D2%9B%D0%B0%D1%80%D0%BE_%D0%BF%D0%BE%D1%87%D1%82%D0%B0_%D0%B2%D0%B0_%D0%BA%D1%83%D1%80%D1%8C%D0%B5%D1%80%D0%BB%D0%B8%D0%BA_%D0%B6%D1%9E%D0%BD%D0%B0%D1%82%D0%BC%D0%B0%D0%BB%D0%B0%D1%80%D0%B8%D0%BD%D0%B8_%D0%B1%D0%BE%D0%B6%D1%85%D0%BE%D0%BD%D0%B0_%D0%BD%D0%B0%D0%B7%D0%BE%D1%80%D0%B0%D1%82%D0%B8_%D0%B2%D0%B0_%D1%80%D0%B0%D1%81%D0%BC%D0%B8%D0%B9%D0%BB%D0%B0%D1%88%D1%82%D0%B8%D1%80%D1%83%D0%B2%D0%B8%D0%B4%D0%B0%D0%BD_%D1%9E%D1%82%D0%BA%D0%B0%D0%B7%D0%B8%D1%88_%D1%82%D0%B0%D1%80%D1%82%D0%B8%D0%B1%D0%B8_%D1%82%D1%9E%D2%93%D1%80%D0%B8%D1%81%D0%B8%D0%B4%D0%B0%D0%B3%D0%B8_%D0%BD%D0%B8%D0%B7%D0%BE%D0%BC%D0%BD%D0%B8_%D1%82%D0%B0%D1%81%D0%B4%D0%B8%D2%9B%D0%BB%D0%B0%D1%88_%D2%B3%D0%B0%D2%9B%D0%B8%D0%B4%D0%B0.md); [Lex](https://lex.uz/docs/5788310) | High | No metadata correction. Keep `repealed`. |
| `test:s3-i14` | It has no final citations and its retained answer already names No. 700 as the replacement. [Final record](../../eval/golden/final/batch-03i.jsonl) | High | No gold correction. Do not add No. 700 merely to resolve a source-status flag. |
| 38 `unknown` documents | Official Lex supports current, non-repealed document status for all 38 rows in the table above. | High | In one metadata-only change, normalize each `documents.status` value from `unknown` to `in_force`, preserving the same Lex IDs and source URLs. |
| All affected gold rows | No direct official source evidence here shows that a cited rule was repealed, superseded, or incorrectly stated. [Gold integrity audit](../Full%20RAG%20system%20audit/gold_integrity_audit.md) | High | Leave gold IDs, citations, answers, expected statuses, groups, and test labels unchanged. |

### Inferences

- The correct next implementation unit is one corpus metadata correction, not a gold-set rewrite. Any such implementation should retain the source URLs and record the official verification date.
- Resolution No. 700 should be treated as the current controlling authority for future substantive work on international postal and courier customs procedure. It should not be inserted into the existing F item solely because the old seed was repealed.

### Gaps

- Do not infer that every citation remains substantively controlling merely from the document-level status result. Keep the audit's separate seed-to-citation and provision-level legal-review queue unchanged.
- Do not alter `test:s3-i14` without a separate authorized review of its substantive not-found determination against Resolution No. 700 and any other relevant current postal-law authority.

## Live status re-check correction (27 Nov 2026)

The earlier table used absence of a repeal banner as a proxy for current status. That is insufficient. A first bulk text scan also proved unsafe: it matched `утратил силу` inside individual repealed provisions and annexes, not only the document-level Lex status header. It must not be used to relabel documents.

Header-only re-check confirms two additional document-level repeals: `lex-5670118` and `lex-6524632`. Their official Lex pages show `Ҳужжат кучини йўқотган`. The other 36 records have no document-level repeal header in the live page's status area, but also lack a separately captured positive `Amalda` marker, so they remain `unknown` rather than becoming `in_force`.

`lex-5670118` affects one test item and was repealed on 21 July 2026 under Cabinet Resolution No. 393. `lex-6524632` affects six dev and one val final items and was repealed on 26 March 2026 under Cabinet Resolution No. 114. This is a source-currency review queue, not authorization to change any gold label. The cited replacement instruments identify the current review target but do not prove that a particular replacement provision supports each old gold proposition.

The current corpus does not contain either replacement: local chunk counts are zero for `lex-8343102` (Resolution 393) and `lex-8096631` (Resolution 114), while it contains 36 chunks for `lex-5670118` and 66 for `lex-6524632`. Therefore a gold-only citation swap would be invalid. The required repair is a versioned corpus refresh that ingests the replacement instruments, records retrieval date and source hashes, and then reruns the affected dev/val source review. Test remains frozen.
