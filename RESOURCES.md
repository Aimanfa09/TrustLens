# TrustLens – Resources

## Folder layout
- data/ – datasets (downloaded and checked)
- legal/ – Indian law texts (download manually, links below)
- papers/ – research papers (download manually, links below)
- indian_apps/ – terms and privacy policies of Indian apps (we collect these next)

## 1. Datasets (already downloaded)

| Dataset | Folder | What it has | Used for |
|---|---|---|---|
| CLAUDETTE ToS corpus | data/CLAUDETTE/ToS | 50 terms of service, 9,414 sentences, 1,032 unfair (about 11%). Labels for 8 unfair types: A arbitration, CH unilateral change, CR content removal, J jurisdiction, LAW choice of law, LTD limitation of liability, TER unilateral termination, USE contract by using | Model 1: fair vs unfair |
| OPP-115 privacy policies | data/OPP-115 | 115 privacy policies, 23,194 annotated data practices in 10 categories (first party collection 8,935; third party sharing 5,221; other 3,548; user choice 1,789; data security 1,008; specific audiences 939; access/edit/deletion 746; policy change 548; data retention 370; do not track 90) | Model 2: what a paragraph is about, then DPDP checklist |
| E-commerce dark patterns (optional extra) | data/dark_patterns/dataset.tsv | 2,356 website texts, labelled dark pattern or not, with category (urgency, scarcity...) | Stretch goal only |

How to read CLAUDETTE: Sentences/<app>.txt has one sentence per line. Labels/<app>.txt has the matching label on the same line (-1 = fair, 1 = unfair). Labels_TER, Labels_LTD etc. give the unfair type.

## 2. Indian law (download and save into legal/)
- DPDP Act 2023 (India Code): https://www.indiacode.nic.in/bitstream/123456789/22037/2/a2023-22.pdf
- DPDP Rules 2025 (gazette text): https://dpdpa.com/DPDP_Rules_2025_English_only.pdf
- PIB explainer on DPDP Rules 2025: https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf
- Consumer Protection (E-Commerce) Rules 2020 (gazette): http://egazette.nic.in/WriteReadData/2020/220661.pdf
- E-Commerce (Amendment) Rules 2026 press release: https://www.pib.gov.in/PressReleaseDetail.aspx?PRID=2308759
- Guidelines for Prevention and Regulation of Dark Patterns 2023: search "Guidelines for Prevention and Regulation of Dark Patterns 2023 consumeraffairs.nic.in"

## 3. Research papers (download and save into papers/)
- CLAUDETTE (Lippi et al., 2019): https://arxiv.org/abs/1805.01217
- OPP-115 corpus paper (Wilson et al., ACL 2016): https://aclanthology.org/P16-1126/
- AI in search of unfairness in consumer contracts (Lagioia et al., 2022): https://doi.org/10.1007/s10603-022-09520-9
- Unfair clause detection across multiple languages (Galassi et al., 2024): https://scholarlypublications.universiteitleiden.nl/access/item%3A4261940/view
- LexGLUE benchmark, includes unfair_tos (Chalkidis et al.): https://arxiv.org/abs/2110.00976
- Dark patterns at scale (Mathur et al., 2019): https://arxiv.org/abs/1907.07032
- Dark patterns dataset (Yada et al.): https://arxiv.org/abs/2211.06543

## 4. Indian apps (collected 9 Dec 2026)
24 documents (terms + privacy policy for 12 apps) in indian_apps/<industry>/. Full list with source links and word counts: indian_apps/sources.csv
- Fintech: Paytm, PhonePe
- Food delivery: Swiggy, Zomato
- Healthcare: Practo, PharmEasy
- Education: Unacademy, PhysicsWallah
- Travel: MakeMyTrip, Ola
- E-commerce: Flipkart, Myntra (replaced gaming: Dream11 and MPL no longer publish their terms on their websites after real-money gaming stopped)
Note: each file starts with SOURCE and COLLECTED lines, and includes some website menu text at the top that will be removed in cleaning.

## 5. Python libraries
See requirements.txt. Install with: pip install -r requirements.txt
