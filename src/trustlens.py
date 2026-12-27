"""TrustLens helper functions, shared by Notebook 04 and the Streamlit app."""
import json
import os
import re

import joblib
import numpy as np
import pandas as pd

TYPE_NAMES = {
    "A": "Arbitration",
    "CH": "Unilateral change",
    "CR": "Content removal",
    "J": "Jurisdiction",
    "LAW": "Choice of law",
    "LTD": "Limitation of liability",
    "TER": "Unilateral termination",
    "USE": "Contract by using",
}

# Plain-words meaning shown to users
TYPE_PLAIN = {
    "A": "Disputes go to private arbitration instead of a normal court.",
    "CH": "They can change the terms or prices whenever they want.",
    "CR": "They can delete your content at their own choice.",
    "J": "You may have to go to a court in a city they choose.",
    "LAW": "A law other than your own may decide disputes.",
    "LTD": "They refuse or cap responsibility, even when something goes wrong.",
    "TER": "They can suspend or close your account, sometimes without notice.",
    "USE": "Just using the app counts as agreeing to everything.",
}

TYPE_WHY = {
    "A": "Arbitration can be costly and removes your right to sue in a public court or join a group claim.",
    "CH": "Prices or rules can change after you sign up, leaving you bound unless you stop using the app.",
    "CR": "Your posts, reviews, or files can vanish without warning or a fair chance to appeal.",
    "J": "Fighting a dispute in another city or country makes legal action too expensive for most users.",
    "LAW": "Foreign laws may give you weaker consumer protections than Indian law.",
    "LTD": "If you lose money or data due to the app's mistake, you may not be able to recover damages.",
    "TER": "You could lose access to your account, wallet, or history without an explanation.",
    "USE": "You are treated as bound by long rules even if you never saw a clear 'I agree' checkbox.",
}


def clean_text(s):
    """Same cleaning used for training data (Notebook 01)."""
    s = str(s).lower()
    s = re.sub(r"-lrb-|-rrb-|-lsb-|-rsb-|``|''", " ", s)
    s = re.sub(r"http\S+|www\.\S+", " url ", s)
    s = re.sub(r"[^a-z0-9\s']", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def keep_real_lines(raw, min_words=6):
    """Drop menu items and repeated lines (Notebook 01, section 4.1)."""
    seen, kept = set(), []
    for line in str(raw).split("\n"):
        line = line.strip()
        if len(line.split()) >= min_words and line not in seen:
            kept.append(line)
            seen.add(line)
    return kept


def split_sentences(lines):
    out = []
    for line in lines:
        for s in re.split(r"(?<=[.;?])\s+(?=[A-Z0-9(])", line):
            if len(s.split()) >= 6:
                out.append(s.strip())
    return out


class TrustLens:
    def __init__(self, model_dir):
        self.unfair = joblib.load(os.path.join(model_dir, "unfair_model.joblib"))
        self.types = joblib.load(os.path.join(model_dir, "unfair_type_model.joblib"))
        self.topics = joblib.load(os.path.join(model_dir, "privacy_topic_model.joblib"))
        um = json.load(open(os.path.join(model_dir, "unfair_model_meta.json")))
        pm = json.load(open(os.path.join(model_dir, "privacy_topic_meta.json")))
        self.unfair_thr, self.type_list = um["threshold"], um["types"]
        self.topic_thr, self.topic_list = pm["threshold"], pm["topics"]
        self.checklist = json.load(open(os.path.join(model_dir, "dpdp_checklist.json")))

    # ---------- Model 1: unfair clauses ----------
    def find_unfair(self, sentences):
        """Return one row per sentence with probability, flag and unfair type(s)."""
        df = pd.DataFrame({"text": sentences})
        if df.empty:
            return df.assign(clean="", proba=0.0, unfair=0, types="")
        df["clean"] = df["text"].apply(clean_text)
        df["proba"] = self.unfair.predict_proba(df["clean"])[:, 1]
        df["unfair"] = (df["proba"] >= self.unfair_thr).astype(int)
        df["types"] = ""
        flagged = df.index[df.unfair == 1]
        if len(flagged):
            tp = self.types.predict_proba(df.loc[flagged, "clean"])
            labels = []
            for row in tp:
                chosen = [self.type_list[j] for j in np.where(row >= 0.5)[0]]
                if not chosen:  # always give at least the most likely type
                    chosen = [self.type_list[int(row.argmax())]]
                labels.append(",".join(chosen))
            df.loc[flagged, "types"] = labels
        return df

    # ---------- Model 2: DPDP checklist ----------
    def check_dpdp(self, paragraphs):
        paragraphs = list(paragraphs)
        clean = [clean_text(p) for p in paragraphs]
        P = self.topics.predict_proba(clean) if paragraphs else np.zeros((0, len(self.topic_list)))
        rows = []
        for c in self.checklist:
            covered, evidence, how = False, "", ""
            if "topics" in c and len(paragraphs):
                cols = [self.topic_list.index(t) for t in c["topics"]]
                score = P[:, cols].max(axis=1)
                if score.max() >= self.topic_thr:
                    covered, evidence, how = True, paragraphs[int(score.argmax())], f"model ({score.max():.2f})"
            if not covered and "phrases" in c:
                for raw in paragraphs:
                    if any(re.search(p, raw.lower()) for p in c["phrases"]):
                        covered, evidence, how = True, raw, "phrase match"
                        break
            rows.append({"item": c["item"], "provision": c["provision"], "covered": covered,
                         "found_by": how, "evidence": evidence[:300]})
        return pd.DataFrame(rows)

    # ---------- Trust score ----------
    @staticmethod
    def trust_score(unfair_share, dpdp_covered, dpdp_total=10):
        """50 points fairness + 50 points privacy.
        Fairness: 50 if no unfair sentences, 0 if 25% or more are unfair (about 2x the CLAUDETTE average).
        Privacy: 5 points per DPDP checklist item covered."""
        fairness = 50 * max(0.0, 1 - unfair_share / 0.25)
        privacy = 50 * dpdp_covered / dpdp_total
        return round(fairness + privacy), round(fairness, 1), round(privacy, 1)

    def analyse(self, terms_text="", privacy_text=""):
        sents = split_sentences(keep_real_lines(terms_text)) if terms_text else []
        paras = keep_real_lines(privacy_text) if privacy_text else []
        unfair = self.find_unfair(sents)
        dpdp = self.check_dpdp(paras) if paras else None
        share = unfair["unfair"].mean() if len(unfair) else 0.0
        covered = int(dpdp["covered"].sum()) if dpdp is not None else 0
        score = self.trust_score(share, covered) if dpdp is not None else None
        return {"sentences": unfair, "dpdp": dpdp, "unfair_share": share, "dpdp_covered": covered, "score": score}


def _pdf_safe(s):
    return str(s).encode("latin-1", "replace").decode("latin-1")


def build_pdf_report(out, risk_level, concerns, rule_txt):
    """Build a concise PDF summary of TrustLens analysis results."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    w = pdf.epw
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(w, 10, "TrustLens Analysis Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(w, 6, _pdf_safe(f"Risk Level: {risk_level} RISK ({rule_txt})"), new_x="LMARGIN", new_y="NEXT")
    pdf.multi_cell(w, 6, _pdf_safe("Top Concerns: " + " | ".join(concerns)), new_x="LMARGIN", new_y="NEXT")
    if out["score"]:
        pdf.multi_cell(w, 7, _pdf_safe(f"Trust Score: {out['score'][0]}/100 (Fairness {out['score'][1]}/50 + Privacy {out['score'][2]}/50)"), new_x="LMARGIN", new_y="NEXT")
    sents, dpdp = out["sentences"], out["dpdp"]
    if len(sents):
        pdf.multi_cell(w, 7, _pdf_safe(f"Terms: {int(sents['unfair'].sum())} unfair out of {len(sents)} sentences ({out['unfair_share']:.1%})"), new_x="LMARGIN", new_y="NEXT")
        flagged = sents[sents.unfair == 1].sort_values("proba", ascending=False).head(15)
        if not flagged.empty:
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 12)
            pdf.multi_cell(w, 8, "Top Flagged Clauses", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9)
            for i, (_, r) in enumerate(flagged.iterrows(), 1):
                codes = r["types"].split(",")
                names = ", ".join(TYPE_NAMES[c] for c in codes)
                pdf.set_font("Helvetica", "B", 9)
                pdf.multi_cell(w, 5, _pdf_safe(f"{i}. [{names} - {r['proba']:.0%}] {r['text'][:220]}"), new_x="LMARGIN", new_y="NEXT")
                pdf.set_font("Helvetica", "", 9)
                for c in codes:
                    pdf.multi_cell(w, 5, _pdf_safe(f"   Plain words: {TYPE_PLAIN[c]} Why it matters: {TYPE_WHY[c]}"), new_x="LMARGIN", new_y="NEXT")
    if dpdp is not None:
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(w, 8, _pdf_safe(f"DPDP Checklist ({out['dpdp_covered']}/{len(dpdp)} covered)"), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        for _, r in dpdp.iterrows():
            mark = "[Covered]" if r["covered"] else "[Missing]"
            pdf.multi_cell(w, 5, _pdf_safe(f"{mark} {r['item']} ({r['provision']})"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(w, 5, "Note: TrustLens is a reading aid, not legal advice, and a flag does not prove a company broke the law.", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def extract_uploaded_text(filename, raw_bytes):
    """Extract plain text from PDF, DOCX, or TXT bytes in memory (no files saved)."""
    import io

    ext = os.path.splitext(filename.lower())[1]
    if ext == ".txt":
        return raw_bytes.decode("utf-8", errors="ignore")
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == ".docx":
        from docx import Document

        doc = Document(io.BytesIO(raw_bytes))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    raise ValueError(f"Unsupported file type: {ext}")


def fetch_policy_url(url, timeout=12):
    """Fetch a public policy URL and extract readable text, or raise a clear message if blocked."""
    from html.parser import HTMLParser
    import requests

    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("Please enter a valid link starting with http:// or https://")

    headers = {"User-Agent": "Mozilla/5.0 (compatible; TrustLens/1.0; +https://github.com/Aimanfa09/TrustLens)"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
    except requests.RequestException as e:
        raise RuntimeError(f"Could not reach this link ({e}). Please paste the text or upload a file instead.")

    if resp.status_code in (401, 403, 429):
        raise RuntimeError(f"This website blocked automated access (HTTP {resp.status_code}). Please copy and paste the policy text or upload a PDF/TXT instead.")
    if resp.status_code >= 400:
        raise RuntimeError(f"Could not load page (HTTP {resp.status_code}). Please check the link or paste the text.")

    ctype = resp.headers.get("content-type", "").lower()
    if "pdf" in ctype or url.lower().split("?")[0].endswith(".pdf"):
        return extract_uploaded_text("policy.pdf", resp.content)
    if "text/plain" in ctype:
        return resp.text

    class _TextExtractor(HTMLParser):
        def __init__(self):
            super().__init__()
            self.skip = 0
            self.parts = []

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "noscript", "svg"):
                self.skip += 1
            elif tag in ("p", "li", "div", "br", "h1", "h2", "h3", "h4", "tr"):
                self.parts.append("\n")

        def handle_endtag(self, tag):
            if tag in ("script", "style", "noscript", "svg") and self.skip > 0:
                self.skip -= 1

        def handle_data(self, data):
            if self.skip == 0 and data.strip():
                self.parts.append(data.strip() + " ")

    parser = _TextExtractor()
    parser.feed(resp.text)
    text = re.sub(r"\n{2,}", "\n", "".join(parser.parts)).strip()
    if len(text.split()) < 30 or "enable javascript" in text.lower() or "cf-browser-verification" in resp.text.lower():
        raise RuntimeError("This page appears to block automated reading or requires JavaScript. Please paste the policy text or upload a PDF/TXT instead.")
    return text
