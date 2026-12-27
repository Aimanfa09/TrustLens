# TrustLens 🔍

**An ML tool that reads the fine print for you.** TrustLens finds unfair clauses in Terms & Conditions and checks privacy policies against what India's **DPDP Act 2023 / DPDP Rules 2025** expect a privacy notice to cover – for apps in any industry.

Imarticus Learning · Data Science Project Competition, Dec 2026 · Aiman Fathima (PGA 49)

**Live app:** https://trustlens-zdhj.onrender.com

---

## Problem statement

Every app user clicks *"I agree"* without reading. Reading the terms and privacy policies of just 12 popular Indian apps would take about **22.8 hours** (273,311 words). These documents often contain clauses that are unfair to users (accounts closed without reason, terms changed at any time, no responsibility for losses), and many privacy policies leave out what the DPDP Rules 2025 require. Companies must comply by **13 May 2027**, but there is no independent tool that checks these documents against Indian law.

## Solution approach

| Step | What | Result |
|---|---|---|
| 1. Data | CLAUDETTE (50 ToS, 9,414 expert-labelled sentences), OPP-115 (115 privacy policies, 3,791 labelled paragraphs), 24 documents from 12 Indian apps in 6 industries | Cleaned, tidy CSVs |
| 2. Unfair clause model | TF-IDF (word pairs, custom stopwords) + Logistic Regression; 4 models compared with 5-fold CV grouped by document; tuned threshold; 8-type multi-label model | **F1 0.76** on 10 unseen documents |
| 3. Privacy topic model + DPDP checklist | One-vs-rest Logistic Regression on 8 privacy topics; 10-item DPDP checklist (7 model-based, 3 transparent phrase rules for India-only items) | **Macro F1 0.72**; checklist agrees with experts **96%** of the time |
| 4. Indian apps | Both models run on 12 apps; 100 clauses labelled and reviewed by AI | Precision **74%**, estimated recall **37%** (domain shift) |
| 5. App | Streamlit: paste, upload (PDF/DOCX/TXT), fetch link, or pick a sample app → risk summary, unfair clauses + highlights, DPDP checklist, PDF export, side-by-side compare, and DPDP gap email draft | [Live app](https://trustlens-zdhj.onrender.com) (`streamlit_app.py`) |

## Key findings (12 Indian apps)

- **10%** of 7,227 terms sentences were flagged unfair (720 clauses).
- **Limitation of liability** is the most common kind (40% of flagged clauses), then unilateral termination (21%) and unilateral change (17%).
- Highest unfair share: Swiggy (16.4%); lowest: PhysicsWallah (3.4%).
- Only **1 of 12** privacy policies mentions **breach notification**, and only 1 of 12 the right to complain to the **Data Protection Board**.
- Trust score: best **Practo (83)**, lowest **Swiggy (57)**.

## Further improvement / next steps

1. Label 1,000+ Indian clauses and retrain, to close the domain-shift gap.
2. Try Legal-BERT to read context, not just words.
3. Add Hindi and regional-language policies.
4. Check app screens for dark patterns (banned in India since 2023).
5. A browser extension that checks the terms at sign-up.

## Justification

Every company in every industry publishes terms and a privacy policy, so the same tool works everywhere. The DPDP deadline (May 2027) makes it timely, companies currently check themselves, and the buyers are clear: compliance teams, law firms, consumer groups, regulators and everyday users.

---

## Repository structure

```
TrustLens/
├── streamlit_app.py          # the app
├── src/trustlens.py          # shared functions (cleaning, models, checklist, trust score)
├── notebooks/
│   ├── 01_data_cleaning_eda.ipynb
│   ├── 02_unfair_clause_model.ipynb
│   ├── 03_privacy_dpdp_model.ipynb
│   └── 04_indian_apps_analysis.ipynb
├── models/                   # trained models + metadata + DPDP checklist
├── data/
│   ├── CLAUDETTE/ToS/        # unfair clause training data
│   ├── OPP-115/              # privacy policy training data (sanitized policies + 0.75 consolidation)
│   ├── processed/            # cleaned CSVs + AI-labelled check of 100 Indian clauses
│   └── results/              # predictions, checklist, trust scores for the 12 apps
├── indian_apps/              # 24 collected documents + sources.csv (URL and date of each)
└── reports/figures/          # charts from the notebooks
```

## How to run

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

To rebuild everything, run the notebooks in order (01 → 04) from the `notebooks/` folder.

## Data sources and credits

- **CLAUDETTE** – Lippi et al., *CLAUDETTE: an automated detector of potentially unfair clauses in online terms of service*, Artificial Intelligence and Law (2019).
- **OPP-115** – Wilson et al., *The Creation and Analysis of a Website Privacy Policy Corpus*, ACL 2016. Usable Privacy Policy Project, Carnegie Mellon University. Made available for research, teaching and scholarship (non-commercial).
- **Indian app documents** – publicly available Terms and Privacy Policies, collected from each company's website on 9 Dec 2026 (see `indian_apps/sources.csv`). Used here only for non-commercial research and education.
- Legal framework: Digital Personal Data Protection Act 2023; DPDP Rules 2025.

TrustLens is a student project. Its scores are a guide for comparison, not legal advice.
