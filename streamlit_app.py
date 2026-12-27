"""TrustLens – checks Terms & Conditions for unfair clauses and privacy policies against India's DPDP law."""
import html
import json
import os
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(ROOT, "src"))
from trustlens import (  # noqa: E402
    TYPE_NAMES,
    TYPE_PLAIN,
    TYPE_WHY,
    TrustLens,
    build_pdf_report,
    extract_uploaded_text,
    fetch_policy_url,
    keep_real_lines,
    split_sentences,
)

st.set_page_config(page_title="TrustLens", page_icon="🔍", layout="wide")
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    h1, h2, h3 { color: #1B365D; }
    .tl-flow { background: #F4F7FA; border-left: 4px solid #2E86AB; padding: 8px 14px;
               border-radius: 6px; margin-bottom: 12px; color: #1B365D; font-size: 0.95rem; }
    @media (max-width: 640px) { .block-container { padding-left: 0.8rem; padding-right: 0.8rem; } }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def load_engine():
    return TrustLens(os.path.join(ROOT, "models"))


@st.cache_data
def load_results():
    res = os.path.join(ROOT, "data", "results")
    return {
        "scores": pd.read_csv(os.path.join(res, "indian_trust_scores.csv")),
        "dpdp": pd.read_csv(os.path.join(res, "indian_dpdp_checklist.csv")),
        "terms": pd.read_csv(os.path.join(res, "indian_terms_predictions.csv")),
        "check": json.load(open(os.path.join(res, "manual_check_summary.json"))),
        "sources": pd.read_csv(os.path.join(ROOT, "indian_apps", "sources.csv")),
        "unfair_meta": json.load(open(os.path.join(ROOT, "models", "unfair_model_meta.json"))),
        "privacy_meta": json.load(open(os.path.join(ROOT, "models", "privacy_topic_meta.json"))),
    }


def read_doc(rel_path):
    with open(os.path.join(ROOT, rel_path), encoding="utf-8", errors="ignore") as f:
        return "\n".join(f.read().split("\n")[3:])  # skip SOURCE/COLLECTED header


tl, R = load_engine(), load_results()

st.title("🔍 TrustLens")
st.caption("Reads the fine print for you: unfair clauses in Terms & Conditions, and privacy gaps under India's DPDP Act 2023 / Rules 2025.")

tab_check, tab_india, tab_how, tab_about = st.tabs(["Check a document", "Indian apps dashboard", "How it works", "About TrustLens"])

# ---------------- Tab 1: check a document ----------------
with tab_check:
    st.markdown("<div class='tl-flow'><b>Flow:</b> 1. Add policy (paste, upload, link, or sample) &rarr; 2. Click <b>Check now</b> &rarr; 3. See summary, clauses &amp; download</div>", unsafe_allow_html=True)
    src = R["sources"]
    apps = sorted(src["app"].unique())
    c1, c2 = st.columns([1, 3])
    choice = c1.selectbox("Start with", ["Paste my own text"] + [f"Sample: {a.title()}" for a in apps])
    terms_default = privacy_default = ""
    if choice.startswith("Sample: "):
        app = choice.replace("Sample: ", "").lower()
        rows = src[src.app == app].set_index("document")
        terms_default = read_doc(rows.loc["terms", "file"])
        privacy_default = read_doc(rows.loc["privacy", "file"])
        c2.info(f"Loaded {app.title()}'s real documents (collected {rows.loc['terms', 'collected']}). "
                f"Sources: {rows.loc['terms', 'source_url']} and {rows.loc['privacy', 'source_url']}")

    a, b = st.columns(2)
    url_terms = a.text_input("Or paste Terms link (optional)", placeholder="https://example.com/terms", key="url_t")
    if a.button("Fetch Terms link", key="btn_ut") and url_terms.strip():
        try:
            st.session_state["fetched_terms"] = fetch_policy_url(url_terms)
            a.success("Terms fetched from link.")
        except Exception as e:
            a.warning(str(e))
    url_priv = b.text_input("Or paste Privacy Policy link (optional)", placeholder="https://example.com/privacy", key="url_p")
    if b.button("Fetch Privacy link", key="btn_up") and url_priv.strip():
        try:
            st.session_state["fetched_priv"] = fetch_policy_url(url_priv)
            b.success("Privacy Policy fetched from link.")
        except Exception as e:
            b.warning(str(e))

    if choice.startswith("Sample: "):
        st.session_state.pop("fetched_terms", None)
        st.session_state.pop("fetched_priv", None)

    up_terms = a.file_uploader("Upload Terms (PDF, DOCX, TXT)", type=["pdf", "docx", "txt"], key="up_t")
    up_priv = b.file_uploader("Upload Privacy Policy (PDF, DOCX, TXT)", type=["pdf", "docx", "txt"], key="up_p")
    if up_terms is not None:
        try:
            terms_default = extract_uploaded_text(up_terms.name, up_terms.getvalue())
        except Exception as e:
            a.error(f"Could not read {up_terms.name}: {e}")
    elif "fetched_terms" in st.session_state:
        terms_default = st.session_state["fetched_terms"]
    if up_priv is not None:
        try:
            privacy_default = extract_uploaded_text(up_priv.name, up_priv.getvalue())
        except Exception as e:
            b.error(f"Could not read {up_priv.name}: {e}")
    elif "fetched_priv" in st.session_state:
        privacy_default = st.session_state["fetched_priv"]

    terms_text = a.text_area("Terms & Conditions", terms_default, height=220,
                             key=f"t_{choice}_{up_terms.name if up_terms else ''}_{len(st.session_state.get('fetched_terms', ''))}",
                             placeholder="Paste the Terms of Use here")
    privacy_text = b.text_area("Privacy Policy", privacy_default, height=220,
                               key=f"p_{choice}_{up_priv.name if up_priv else ''}_{len(st.session_state.get('fetched_priv', ''))}",
                               placeholder="Paste the Privacy Policy here")

    if st.button("Check now", type="primary"):
        if not terms_text.strip() and not privacy_text.strip():
            st.warning("Paste at least one document first.")
            st.stop()
        status_box = st.info("Your terms and policies are being analysed. Please wait a few seconds...")
        prog = st.progress(10, text="Preparing text...")
        sents_in = split_sentences(keep_real_lines(terms_text)) if terms_text else []
        paras_in = keep_real_lines(privacy_text) if privacy_text else []
        prog.progress(40, text="Checking Terms & Conditions for unfair clauses...")
        sents = tl.find_unfair(sents_in)
        prog.progress(75, text="Checking Privacy Policy against DPDP checklist...")
        dpdp = tl.check_dpdp(paras_in) if paras_in else None
        prog.progress(95, text="Calculating Trust Score...")
        share = sents["unfair"].mean() if len(sents) else 0.0
        covered = int(dpdp["covered"].sum()) if dpdp is not None else 0
        score = tl.trust_score(share, covered) if dpdp is not None else None
        out = {"sentences": sents, "dpdp": dpdp, "unfair_share": share, "dpdp_covered": covered, "score": score}
        st.session_state["last_result"] = out
        st.session_state["last_terms"] = terms_text
        st.session_state["last_privacy"] = privacy_text
        prog.empty()
        status_box.empty()

    if "last_result" in st.session_state:
        out = st.session_state["last_result"]
        sents, dpdp = out["sentences"], out["dpdp"]

        # Feature 1: Risk summary card (High / Medium / Low, top 3 concerns, rule used)
        if out["score"]:
            sc_val = out["score"][0]
            risk_level = "HIGH" if sc_val < 60 else ("MEDIUM" if sc_val < 75 else "LOW")
            rule_txt = "Trust Score < 60 = High, 60–74 = Medium, 75+ = Low"
        elif len(sents):
            sh = out["unfair_share"]
            risk_level = "HIGH" if sh >= 0.15 else ("MEDIUM" if sh >= 0.08 else "LOW")
            rule_txt = "Unfair share ≥ 15% = High, 8–14.9% = Medium, < 8% = Low"
        else:
            cov = out["dpdp_covered"]
            risk_level = "HIGH" if cov < 5 else ("MEDIUM" if cov < 8 else "LOW")
            rule_txt = "DPDP items < 5 = High, 5–7 = Medium, 8–10 = Low"

        concerns = []
        if len(sents) and sents["unfair"].sum() > 0:
            top_t = sents[sents.unfair == 1]["types"].str.split(",").explode().map(TYPE_NAMES).value_counts().head(3)
            concerns.extend([f"{k} ({v} clauses)" for k, v in top_t.items()])
        if dpdp is not None:
            missing = dpdp[~dpdp["covered"]]["item"].tolist()
            if missing:
                concerns.append("Missing DPDP: " + ", ".join(missing[:3]))
        concerns = concerns[:3] or ["No major unfairness or DPDP gaps detected"]

        with st.container(border=True):
            badge = {"HIGH": "🔴 HIGH RISK", "MEDIUM": "🟠 MEDIUM RISK", "LOW": "🟢 LOW RISK"}[risk_level]
            st.markdown(f"### Risk Summary: {badge}")
            st.write("**Top 3 concerns:** " + " · ".join(concerns))
            st.caption(f"Rule used: {rule_txt}")

        m1, m2, m3, m4 = st.columns(4)
        if out["score"]:
            m1.metric("Trust score", f"{out['score'][0]} / 100")
        m2.metric("Sentences read", f"{len(sents):,}")
        m3.metric("Unfair clauses", int(sents["unfair"].sum()) if len(sents) else 0,
                  f"{out['unfair_share']:.1%} of sentences" if len(sents) else None, delta_color="off")
        if dpdp is not None:
            m4.metric("DPDP items covered", f"{out['dpdp_covered']} / {len(dpdp)}")
        if out["score"]:
            st.caption(f"Score = fairness {out['score'][1]} / 50 + privacy {out['score'][2]} / 50. "
                       "A comparison guide, not legal advice.")

        if len(sents):
            st.subheader("Unfair clauses found")
            flagged = sents[sents.unfair == 1].sort_values("proba", ascending=False)
            if flagged.empty:
                st.success("No unfair clauses found.")
            else:
                type_counts = flagged["types"].str.split(",").explode().map(TYPE_NAMES).value_counts()
                selected_types = st.multiselect("Filter by risk type", options=list(type_counts.index),
                                                default=list(type_counts.index))
                filtered = flagged[flagged["types"].apply(
                    lambda s: any(TYPE_NAMES[c] in selected_types for c in s.split(","))
                )] if selected_types else flagged.iloc[0:0]
                filt_counts = (filtered["types"].str.split(",").explode().map(TYPE_NAMES).value_counts()
                               if len(filtered) else type_counts.iloc[0:0])
                st.plotly_chart(px.bar(filt_counts, orientation="h", labels={"value": "Clauses", "index": ""},
                                       height=280).update_layout(showlegend=False, margin=dict(t=10, b=10)),
                                width="stretch")
                if filtered.empty:
                    st.info("No clauses match the selected risk types.")
                else:
                    show = st.slider("How many to show", 1, max(1, len(filtered)), min(15, len(filtered)))
                    for _, r in filtered.head(show).iterrows():
                        codes = r["types"].split(",")
                        names = ", ".join(TYPE_NAMES[c] for c in codes)
                        with st.expander(f"⚠️ {names} · {r['proba']:.0%} sure — {r['text'][:110]}..."):
                            st.write(r["text"])
                            for c in codes:
                                st.markdown(f"**In plain words:** {TYPE_PLAIN[c]}")
                                st.markdown(f"**Why it matters:** {TYPE_WHY[c]}")
                with st.expander("View full Terms with risky sentences highlighted"):
                    parts = []
                    for _, r in sents.iterrows():
                        txt = html.escape(r["text"])
                        if r["unfair"] == 1:
                            lbl = html.escape(", ".join(TYPE_NAMES[c] for c in r["types"].split(",")))
                            parts.append(f"<mark style='background:#fde2e1;padding:2px 4px;border-radius:3px;'><b>[{lbl}]</b> {txt}</mark>")
                        else:
                            parts.append(txt)
                    st.markdown(
                        f"<div style='max-height:360px;overflow-y:auto;padding:12px;border:1px solid #ddd;border-radius:6px;line-height:1.6;'>{' '.join(parts)}</div>",
                        unsafe_allow_html=True,
                    )

        if dpdp is not None:
            st.subheader("DPDP privacy checklist")
            for _, r in dpdp.iterrows():
                icon = "✅" if r["covered"] else "❌"
                with st.expander(f"{icon} {r['item']}  ·  {r['provision']}"):
                    if r["covered"]:
                        st.write(f"Found by {r['found_by']}:")
                        st.caption(r["evidence"])
                    else:
                        st.write("Not found in this policy.")

            missing_dpdp = dpdp[~dpdp["covered"]]
            if not missing_dpdp.empty:
                gap_lines = "\n".join(f"- {r['item']} ({r['provision']})" for _, r in missing_dpdp.iterrows())
                draft_msg = (
                    "Subject: Query regarding Privacy Notice alignment with India's DPDP Act, 2023\n\n"
                    "Dear Privacy / Grievance Officer,\n\n"
                    "I reviewed your Privacy Policy and noticed the following points under the Digital Personal Data Protection Act, 2023 / DPDP Rules, 2025 were not clearly visible:\n\n"
                    f"{gap_lines}\n\n"
                    "Could you please clarify where these rights and details are covered, or share an updated notice?\n\n"
                    "Thank you,\n[Your Name]"
                )
                with st.expander("Draft message to the company about DPDP gaps"):
                    st.text_area("Copy or edit before sending", draft_msg, height=220, key="dpdp_draft_msg")
                    st.download_button("Download draft message (.txt)", data=draft_msg,
                                       file_name="dpdp_gap_message.txt", mime="text/plain")
            else:
                st.success("All 10 DPDP checklist items appear covered—no gap message needed.")

        st.subheader("Download report")
        pdf_bytes = build_pdf_report(out, risk_level, concerns, rule_txt)
        st.download_button("Download results as PDF", data=pdf_bytes,
                           file_name="trustlens_report.pdf", mime="application/pdf")

    st.divider()
    with st.expander("Compare two policies side-by-side"):
        ca, cb = st.columns(2)
        app_opts = [f"Sample: {a.title()}" for a in apps] + ["Paste custom text"]
        pick_a = ca.selectbox("Policy A", app_opts, index=0, key="cmp_a")
        pick_b = cb.selectbox("Policy B", app_opts, index=min(1, len(app_opts) - 1), key="cmp_b")

        def _get_pair(pick, col, k):
            if pick.startswith("Sample: "):
                nm = pick.replace("Sample: ", "").lower()
                rows = src[src.app == nm].set_index("document")
                return read_doc(rows.loc["terms", "file"]), read_doc(rows.loc["privacy", "file"]), nm.title()
            t = col.text_area(f"Terms ({k})", height=120, key=f"cmp_t_{k}")
            p = col.text_area(f"Privacy ({k})", height=120, key=f"cmp_p_{k}")
            return t, p, f"Policy {k}"

        ta, pa, la = _get_pair(pick_a, ca, "A")
        tb, pb, lb = _get_pair(pick_b, cb, "B")
        if st.button("Compare policies", key="btn_cmp"):
            if not (ta.strip() or pa.strip()) or not (tb.strip() or pb.strip()):
                st.warning("Provide text for both Policy A and Policy B.")
            else:
                ra = tl.analyse(ta, pa)
                rb = tl.analyse(tb, pb)
                c1, c2 = st.columns(2)
                c1.markdown(f"**{la}**")
                if ra["score"]:
                    c1.metric("Trust score", f"{ra['score'][0]} / 100")
                c1.metric("Unfair share", f"{ra['unfair_share']:.1%}" if len(ra["sentences"]) else "N/A")
                c1.metric("DPDP covered", f"{ra['dpdp_covered']} / 10" if ra["dpdp"] is not None else "N/A")

                c2.markdown(f"**{lb}**")
                if rb["score"]:
                    c2.metric("Trust score", f"{rb['score'][0]} / 100")
                c2.metric("Unfair share", f"{rb['unfair_share']:.1%}" if len(rb["sentences"]) else "N/A")
                c2.metric("DPDP covered", f"{rb['dpdp_covered']} / 10" if rb["dpdp"] is not None else "N/A")

                if ra["dpdp"] is not None and rb["dpdp"] is not None:
                    cmp_df = pd.DataFrame({
                        "DPDP Item": ra["dpdp"]["item"],
                        la: ra["dpdp"]["covered"].map({True: "✅", False: "❌"}),
                        lb: rb["dpdp"]["covered"].map({True: "✅", False: "❌"}),
                    })
                    st.dataframe(cmp_df, hide_index=True, width="stretch")

# ---------------- Tab 2: Indian apps dashboard ----------------
with tab_india:
    sc, dp, terms = R["scores"], R["dpdp"], R["terms"]
    st.subheader("12 Indian apps, 6 industries")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Terms sentences read", f"{len(terms):,}")
    k2.metric("Flagged unfair", f"{int(terms.unfair.sum()):,}", f"{terms.unfair.mean():.1%}", delta_color="off")
    k3.metric("Best trust score", f"{sc.iloc[0].app.title()} ({sc.iloc[0].trust_score})")
    k4.metric("Lowest trust score", f"{sc.iloc[-1].app.title()} ({sc.iloc[-1].trust_score})")

    c1, c2 = st.columns(2)
    long = sc.melt(id_vars=["app", "industry"], value_vars=["fairness_pts", "privacy_pts"],
                   var_name="part", value_name="points")
    long["part"] = long["part"].map({"fairness_pts": "Fairness", "privacy_pts": "Privacy (DPDP)"})
    fig = px.bar(long, y="app", x="points", color="part", orientation="h", title="Trust score by app",
                 category_orders={"app": sc.sort_values("trust_score", ascending=False).app.tolist()},
                 color_discrete_map={"Fairness": "#2E86AB", "Privacy (DPDP)": "#4C9F70"})
    c1.plotly_chart(fig.update_layout(xaxis_range=[0, 100], legend_title=""), width="stretch")

    ind = sc.groupby("industry")[["trust_score", "unfair_share"]].mean().reset_index().sort_values("trust_score")
    c2.plotly_chart(px.bar(ind, x="trust_score", y="industry", orientation="h", title="Average trust score by industry",
                           text=ind["trust_score"].round(1)).update_layout(xaxis_range=[0, 100]),
                    width="stretch")

    types = terms[terms.unfair == 1].assign(t=lambda d: d["types"].str.split(",")).explode("t").reset_index(drop=True)
    types["Type"] = types["t"].map(TYPE_NAMES)
    mix = pd.crosstab(types["industry"], types["Type"], normalize="index").round(2)
    st.plotly_chart(px.imshow(mix, text_auto=".0%", color_continuous_scale="Reds", aspect="auto",
                              title="What kind of unfairness, by industry"), width="stretch")

    matrix = dp.pivot_table(index="app", columns="item", values="covered")
    matrix = matrix[[c["item"] for c in tl.checklist]]
    st.plotly_chart(px.imshow(matrix, color_continuous_scale=["#D1495B", "#4C9F70"], aspect="auto", zmin=0, zmax=1,
                              title="DPDP checklist: green = covered, red = missing").update_coloraxes(showscale=False),
                    width="stretch")
    st.dataframe(sc[["industry", "app", "trust_score", "unfair_share", "dpdp_covered"]], hide_index=True,
                 width="stretch")

# ---------------- Tab 3: how it works ----------------
with tab_how:
    um, pm, chk = R["unfair_meta"], R["privacy_meta"], R["check"]
    st.markdown(f"""
**1. Unfair clause model** – TF-IDF + Logistic Regression trained on the CLAUDETTE corpus (50 Terms of Service, 9,414 expert-labelled sentences, 8 unfair types).
Tested on 10 unseen documents: **F1 {um['test_scores']['f1']}**, precision {um['test_scores']['precision']}, recall {um['test_scores']['recall']}.

**2. Privacy topic model** – one-vs-rest Logistic Regression trained on OPP-115 (115 privacy policies labelled by law students).
Tested on 23 unseen policies: **macro F1 {pm['test_macro_f1']}**; checklist agrees with the experts **{pm['policy_level_agreement']:.0%}** of the time.

**3. DPDP checklist** – 10 items. 7 use the topic model; India-only items (grievance officer, Data Protection Board, breach notification) use transparent phrase rules, since no labelled Indian data exists.

**4. Checked on Indian text (AI-labelled)** – 100 Indian clauses labelled and reviewed by AI: precision **{chk['precision']:.0%}**, estimated recall **{chk['recall_est']:.0%}**. The drop from the test score shows domain shift (EU/US training data vs Indian wording).

**Trust score** = fairness (50 points, 0 at 25% unfair sentences) + privacy (5 points per DPDP item).

**Limits:** word-based models miss context; the score is a guide, not legal advice. Next steps: label more Indian clauses, try Legal-BERT, add Hindi and regional-language policies.
""")

# ---------------- Tab 4: About TrustLens ----------------
with tab_about:
    st.subheader("The problem")
    st.info(
        "We click **\"I agree\"** in seconds, because terms and privacy policies are long and full of legal words. "
        "In a **2019 CUTS International survey** of **2,160 people** in six Indian states, only **11%** said they read privacy policies. "
        "So people may give away data, money, or rights without knowing it."
    )
    st.success(
        "**The solution — TrustLens:** Paste a policy or Terms & Conditions (or pick a sample Indian app) and click **Check now**. "
        "TrustLens points out possibly unfair clauses in simple words and checks the privacy policy against 10 DPDP Act points before you accept."
    )
    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("**What are Terms and Conditions?**")
            st.write("The rules you agree to when using an app: what you can do, what the company can do, payments, refunds, account closure, and disputes.")
        with st.container(border=True):
            st.markdown("**Why read before accepting?**")
            st.write("Clicking \"I agree\" can mean accepting data sharing, automatic charges, changes without clear notice, or limits on your right to complain.")
    with c2:
        with st.container(border=True):
            st.markdown("**What is a Privacy Policy?**")
            st.write("It explains what personal data a company collects, why, who it is shared with, how long it is kept, and what choices you have.")
        with st.container(border=True):
            st.markdown("**What is the DPDP Act, 2023?**")
            st.write(
                "India's law for digital personal data. Companies need a valid reason (such as consent) to use your data; you can ask to see, correct, or erase it, withdraw consent, and complain. "
                "Its rules were notified in November 2025; most main duties apply from **13 May 2027** (status as of December 2026)."
            )
    st.warning("**Please note:** TrustLens can miss things or be wrong. It is a reading aid, not legal advice, and a flag does not prove a company broke the law.")
