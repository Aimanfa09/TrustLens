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
