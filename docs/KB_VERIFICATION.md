# Knowledge base verification (voice agent)

Run date: 2026-12-02. Scope: `api/kb/*.json`, 244 entries after this run (240 drafted plus 4 added). Nothing was deleted.

## What was checked, and how

- Every `source_url` (49 distinct URLs, many of them PDFs) was fetched with `curl` (browser user agent, only the URL sent). PDFs were converted with `pdftotext`; HTML pages were reduced to text. All 49 returned content.
- For each of the 154 drafted entries that contain digits, every number was located in the fetched text together with its unit and the entry's context words, and the surrounding passage was read: crop, region, stage and practice had to match. A script found the passages; the verdicts were made by reading them. Two-column PDFs come out of text extraction in a jumbled order, so where a passage was ambiguous it was re-read in the PDF's own layout (for example the ragi variety table).
- The 86 drafted entries without numbers are marked `no numbers`; their claims were only spot-checked, not re-checked sentence by sentence.
- "Numbers match source" means the figure is on the cited page with the same meaning and unit. It is **not** an agronomic review. Every entry keeps `review_status` "machine-drafted ...; needs agronomist review".
- Not used: search snippets, memory, any page other than the cited one.

## Result (entries with numbers: 156 = 154 drafted + 2 new)

| Outcome | Count |
|---|---|
| Numbers match source, unchanged | 151 (149 drafted + 2 new) |
| Corrected (unsupported claim or figure removed, the rest verified) | 3 |
| Stripped (`numbers_verified` false, text rewritten without the figure) | 2 |
| Source not reachable | 0 |
| Entries without numbers | 88 (86 drafted + 2 new) |
| Pesticide / fungicide / botanical-product dose entries (`topic_sensitive: pesticide_dose`) | 10 |

No drafted number was replaced by a *different* number on the source page, so no number was "corrected to the source's figure". The errors were figures attached to the wrong thing, or claims that are not on the cited page.

### Corrected, stripped and relabelled entries

| Entry | Before | After | Source / reason |
|---|---|---|---|
| maize-excess_rain-2 | earthing covers stems "up to 10-15 cm" | figure removed (stripped) | Indian Farming 2025 spring maize article: 10-15 cm is the crop height for the first irrigation, not an earthing depth |
| storage-6 | granary raised "at least 90 cm", wire mesh "no larger than 12 mm" | figures removed (stripped) | FAO S1250E: 90 cm legs belong to one improved granary design; 12 mm chicken wire appears only in a ferrocement store |
| soybean-harvest-storage-2 | "PAU Punjab advises not above 7 percent" | removed; 10 percent (Assam) kept | 7 percent is not on the cited Assam page (the nearest "7" is a liming interval) |
| ragi-variety-1 | named GPU 28, GPU 26, GPU 48 | names removed; CFMV-2 kept | the GPU varieties are not on the cited ICAR-IIMR page |
| jowar-harvest_storage-1 | maturity "shows as a dark spot at the base of the grain" | phrase removed | not on the cited page; 110-120 days and 25% moisture match |
| drought-1 to drought-5 | "FAO says ..." | "In its review for sub-Saharan Africa, FAO ..." | the FAO page is a sub-Saharan Africa review; 1,000 m3 per hectare per season (drought-3) matches it |

### Region labels

About 80 drafted entries (about 100 are region-labelled in total) drawn from state- or zone-specific sources had no region in the first sentence; they now all name the region in the first sentence (Assam, Punjab, Haryana, Rajasthan, Bihar, Odisha, Andhra Pradesh and Maharashtra, north-western Indo-Gangetic plains, Indo-Gangetic plains, north east plain zone, northern plains, eastern India); the `region` field holds the key. National sources are `India`, FAO storage pages `global`, FAO drought pages `sub-Saharan Africa`. The prefix was added by script to the drafted sentence ("In Punjab, mix soybean seed ..."), so a few sentences read stiffly; the agent paraphrases them.

### Runtime behaviour (`api/knowledge.py` `present()`, used by `search_knowledge`)

- Verified entries and reviewed advice lines: text as written, plus `source`, `region`, `review_status`.
- `numbers_verified` false, or no verification status at all with digits in the text (fail safe): the hand-written `text_en_safe` if present, otherwise whole sentences containing digits or spelled-out quantities are dropped (never a half sentence; if nothing is left a fixed generic sentence is used). The result carries `caution`: "exact figures not verified; refer the farmer to the KVK or Kisan Call Centre (1800-180-1551) for doses and dates". The source label loses volume and year digits.
- `topic_sensitive: pesticide_dose` (jowar-pest-2, jowar-pest-4, jowar-pest-5, bajra-pest-1, ragi-pest-1, ragi-pest-2, ragi-pest-3, gram-pest-2, tur-harvest-storage-1, moong-pest-3): hand-written `text_en_safe` without doses, and a caution to follow the product label and local extension advice. Their numbers are verified against the source but are not spoken. Microbial seed treatments (Trichoderma, Pseudomonas, Rhizobium) and black pepper powder against storage pests were not treated as pesticides: an agronomist may decide otherwise.
- Tests (`api/tests/test_live_agent.py`, `test_kb_*`): new fields on every entry; region named in the first sentence; no digits other than the Kisan Call Centre number in text, caution and source label of restricted entries, checked directly and through the tool; the strip fallback; verified entries keep their figures.

## Per source URL

| Source | Entries | With numbers | Verified as drafted | Corrected | Stripped | Unreachable | No numbers |
|---|---|---|---|---|---|---|---|
| http://oar.icrisat.org/2398/1/Pearl_Millet_production.pdf | 10 | 7 | 7 | 0 | 0 | 0 | 3 |
| https://dfpd.gov.in/WriteReadData/Other/nfsa_1.pdf | 5 | 4 | 4 | 0 | 0 | 0 | 1 |
| https://enam.gov.in/web/ | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| https://epubs.icar.org.in/index.php/IJAgS/article/download/163712/64868/513236 | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| https://epubs.icar.org.in/index.php/IJAgS/article/download/175307/67629/548117 | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| https://epubs.icar.org.in/index.php/IndFarm/article/download/112598/47259/326909 | 5 | 3 | 3 | 0 | 0 | 0 | 2 |
| https://epubs.icar.org.in/index.php/IndFarm/article/download/133793/50127/361734 | 6 | 4 | 4 | 0 | 0 | 0 | 2 |
| https://epubs.icar.org.in/index.php/IndFarm/article/download/141403/53894/553835 | 7 | 5 | 5 | 0 | 0 | 0 | 2 |
| https://epubs.icar.org.in/index.php/IndFarm/article/download/144407/64548/507311 | 4 | 4 | 3 | 0 | 1 | 0 | 0 |
| https://epubs.icar.org.in/index.php/IndFarm/article/download/157561/62901/493518 | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| https://epubs.icar.org.in/index.php/IndFarm/article/download/174440/64155/505251 | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| https://epubs.icar.org.in/index.php/IndFarm/article/view/131717 | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| https://epubs.icar.org.in/index.php/JWR/article/download/111211/44465/297751 | 4 | 2 | 2 | 0 | 0 | 0 | 2 |
| https://epubs.icar.org.in/index.php/JWR/article/download/90083/36774/231170 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| https://fw.pmkisan.gov.in/Documents/Revised%20Operational%20Guidelines%20-%20PM-Kisan%20Scheme.pdf | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| https://icar.org.in/en/node/7876 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| https://icar.org.in/en/node/9487 | 2 | 1 | 1 | 0 | 0 | 0 | 1 |
| https://icar.org.in/sites/default/files/2022-06/CWR-05-03-2021.pdf | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| https://icar.org.in/sites/default/files/2022-07/CWR-21-04-2022.pdf | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| https://icar.org.in/sites/default/files/2022-07/CWR-28-03-2022.pdf | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| https://icar.org.in/sites/default/files/2022-12/ICAR%20Reporter%20July-September%202022-Final.pdf | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/Rabi/Lentil.pdf | 8 | 6 | 6 | 0 | 0 | 0 | 2 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/Rabi/Summerblackgram.pdf | 2 | 1 | 1 | 0 | 0 | 0 | 1 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/Rabi/Summergreengram.pdf | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/kharif/Blackgram.pdf | 7 | 5 | 5 | 0 | 0 | 0 | 2 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/kharif/Greengram.pdf | 8 | 7 | 7 | 0 | 0 | 0 | 1 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/kharif/Pigeonpea.pdf | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| https://kvkchirang.aau.ac.in/pdf/package_of_practice/kharif/Soyabean.pdf | 3 | 2 | 1 | 1 | 0 | 0 | 1 |
| https://mausam.imd.gov.in/imd_latest/contents/pdf/gkms_sop.pdf | 5 | 0 | 0 | 0 | 0 | 0 | 5 |
| https://millets.res.in/farmer/2025/Millets_chalisa/English/2Millets_chalisa_kharif_sorghum.pdf | 5 | 5 | 4 | 1 | 0 | 0 | 0 |
| https://millets.res.in/farmer/Recommended_package_of_Practices_Kharif.pdf | 9 | 7 | 7 | 0 | 0 | 0 | 2 |
| https://mkisan.gov.in/Home/KCCFeature | 3 | 2 | 2 | 0 | 0 | 0 | 1 |
| https://nrega.dord.gov.in/ (new) | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| https://oar.icrisat.org/10214/ | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| https://oar.icrisat.org/8705/1/CulturalManagement.pdf | 6 | 3 | 3 | 0 | 0 | 0 | 3 |
| https://pmfby.gov.in/pdf/Revised_Operational_Guidelines.pdf | 14 | 7 | 7 | 0 | 0 | 0 | 7 |
| https://pmkisan.gov.in/ (new) | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| https://pmkisan.gov.in/Documents/RevisedPM-KISANOperationalGuidelines(English).pdf | 4 | 2 | 2 | 0 | 0 | 0 | 2 |
| https://pmksy.gov.in/ | 2 | 0 | 0 | 0 | 0 | 0 | 2 |
| https://www.fao.org/4/X8234E/x8234e08.htm | 2 | 1 | 1 | 0 | 0 | 0 | 1 |
| https://www.fao.org/4/i2230e/i2230e06.pdf | 5 | 1 | 1 | 0 | 0 | 0 | 4 |
| https://www.fao.org/4/s1250e/S1250E0w.htm | 3 | 1 | 0 | 0 | 1 | 0 | 2 |
| https://www.fao.org/4/x5036e/x5036E1d.htm | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| https://www.fao.org/4/x5048e/x5048E04.htm | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| https://www.fao.org/4/x5065e/x5065e04.htm | 3 | 3 | 3 | 0 | 0 | 0 | 0 |
| https://www.fao.org/4/y4011e/y4011e0u.htm | 6 | 3 | 3 | 0 | 0 | 0 | 3 |
| https://www.icar-crida.res.in/assets/img/Books/2008-09/Cereals.pdf | 4 | 3 | 3 | 0 | 0 | 0 | 1 |
| https://www.millets.res.in/farmer/2025/Millets_chalisa/English/6Millets_chalisa_finger_miillet.pdf | 13 | 11 | 10 | 1 | 0 | 0 | 2 |
| https://www.pau.edu/content/ccil/pf/pp_kharif.pdf | 28 | 16 | 16 | 0 | 0 | 0 | 12 |
| https://www.pau.edu/content/ccil/pf/pp_rabi.pdf | 16 | 12 | 12 | 0 | 0 | 0 | 4 |
| https://www.rbi.org.in/commonman/english/scripts/Notification.aspx?Id=2311 | 5 | 2 | 2 | 0 | 0 | 0 | 3 |

(`Corrected` counts the entries listed above under that source; `Stripped` means `numbers_verified` false. The ICAR CRIDA weekly bulletins, GKMS SOP, PMKSY and the ICAR contingency pages carry no numeric claims in the KB.)

## Sources that could not be opened

None of the 49 cited URLs failed. For the coverage gaps, these were tried and were not usable:

- soilhealth.dac.gov.in: returns an empty page shell (JavaScript only); nothing to read. **No Soil Health Card entry was added.**
- cacp.da.gov.in opened but has no readable MSP statement; cacp.dacnet.nic.in, iipr.icar.gov.in, iipr.res.in, iimr.icar.gov.in, maize-iimr.res.in, iiwbr.icar.gov.in and farmer.gov.in did not connect. iiwbr.org.in and icar-iirr.org opened but gave no usable heat or yellow rust text. **No MSP, wheat yellow rust, pulse heat or drought, or rice and maize heat entries were added.** Per project rule no MSP rupee values are in the KB.

## Added entries (opened and read on 2026-12-02)

- mgnrega-1, mgnrega-2 from nrega.dord.gov.in: at least 100 days of guaranteed wage employment per financial year; work on demand, with employment within 15 days of demand; wages paid directly into bank accounts. The page may lag legal changes: confirm with the Gram Panchayat.
- pm_kisan-6, pm_kisan-7 from pmkisan.gov.in: eKYC is mandatory (biometric option through CSC, the mobile app or a State login); benefits can be withheld in suspected exclusion cases until verification; Know Your Status. The portal's instalment numbers, dates and cut-off date were deliberately not copied.

## What an agronomist still needs to review

1. Every entry: all 244 remain machine-drafted. Number matching does not show that advice suits a district, variety, soil or season.
2. The 10 pesticide-dose entries: decide whether the safe wording is enough, and whether Trichoderma, Rhizobium and neem-based items should be treated as sensitive too.
3. Region transfer: Assam KVK Chirang packages (2021), PAU Punjab packages, Odisha, Bihar and Haryana trials are labelled by region but may not hold for neighbouring states. Fertiliser advice from them is spoken when verified.
4. The FAO drought and storage pages are international (sub-Saharan Africa, general tropical): check whether they belong in an India knowledge base.
5. Scheme figures change: PMFBY premium shares (2, 1.5 and 5 percent) and dates come from the Revised Operational Guidelines PDF; PM-KISAN Rs 6,000 and the instalment rule from two guideline PDFs; KCC limits from the RBI master circular; NFSA entitlements from the Act. A scheme officer should confirm they are current.
6. The entries edited in this run (the table above) were rewritten from the source by this run, not by an agronomist.
7. The 86 drafted entries without numbers were only spot-checked for claim accuracy.
