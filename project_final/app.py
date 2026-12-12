"""Local presentation dashboard. Run: python -m streamlit run app.py"""
import json
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
FINAL = ROOT / "results/final"
SYSTEMS = {
    "Online Boutique": "online_boutique",
    "Astronomy Shop": "astronomy_shop",
    "Bank of Anthos": "bank_of_anthos",
    "Social Network": "social_network",
    "Hotel Reservation": "hotel_reservation",
}
st.set_page_config(page_title="ArchRisk AI", page_icon="🔗", layout="wide")
st.title("ArchRisk AI 2.0")
st.caption("Architecture intelligence · EM 626 | Structural risk is not outage probability.")
page = st.sidebar.radio("Explore", ["Architecture explorer", "New design analysis", "Research results", "Fault injection"])
def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))
def show_image(path):
    if path.exists():
        st.image(str(path), use_container_width=True)
    else:
        st.info("Figure not available: " + path.name)
def table(df):
    st.dataframe(df, use_container_width=True, hide_index=True)
if page == "Architecture explorer":
    system = SYSTEMS[st.selectbox("Benchmark architecture", list(SYSTEMS))]
    df = pd.read_csv(FINAL / "node_predictions.csv")
    df = df[(df.system == system) & (df.seed == 0)].copy()
    df["Risk tier"] = df.tier_pred.map({0:"Low",1:"Medium",2:"High"})
    df = df.sort_values("pred_graphgps", ascending=False)
    a,b,c = st.columns(3)
    a.metric("Components", len(df))
    b.metric("High risk", int((df.tier_pred == 2).sum()))
    c.metric("Highest predicted impact", f"{df.pred_graphgps.max():.1%}")
    st.caption("Saved held-out predictions, seed 0; reference architecture.")
    show_image(ROOT / "figures/final" / f"risk_network_{system}.png")
    table(df[["component","type","pred_graphgps","label","Risk tier"]].rename(columns={"pred_graphgps":"Predicted structural impact","label":"Simulated structural impact"}))
    advice = FINAL / f"advice_{system}.md"
    if advice.exists():
        with st.expander("Saved evidence-grounded recommendations"):
            st.markdown(advice.read_text(encoding="utf-8"))
            st.caption("Grounding checks do not establish mitigation effectiveness.")
elif page == "New design analysis":
    st.subheader("Analyze a design")
    mode = st.radio("Input", ["Saved extraction (no API)", "Upload design document (live LLM)", "Upload extraction JSON"])
    saved = sorted((ROOT / "extracted_blind").glob("run1/*.json"))
    upload = None
    selected = None
    if mode.startswith("Saved"):
        selected = st.selectbox("Extraction", saved, format_func=lambda p:p.stem)
    else:
        upload = st.file_uploader("Input file", type=["md","txt"] if mode.startswith("Upload design") else ["json"])
    exclude = st.selectbox("Exclude benchmark from training (if analyzing a known system)", ["None"] + list(SYSTEMS.values()))
    quick = st.checkbox("Quick demo training (not full benchmark quality)", value=True)
    st.info("Live document extraction requires a working local .env. Uploaded design text is sent to the configured LLM provider. Do not upload confidential designs.")
    generate_advice = st.checkbox("Generate LLM mitigation advice (requires API key)", value=False)
    if st.button("Analyze", type="primary", disabled=selected is None and upload is None):
        name = "ui_" + uuid.uuid4().hex[:12]
        with tempfile.TemporaryDirectory() as tmp:
            if upload is not None:
                source = Path(tmp) / ("input.json" if mode.endswith("JSON") else "input.md")
                source.write_bytes(upload.getvalue())
            else:
                source = selected
            cmd = [sys.executable, str(ROOT / "src/predict.py"), "--doc" if mode.startswith("Upload design") else "--extraction", str(source), "--name", name]
            if exclude != "None":
                cmd += ["--exclude", exclude]
            if quick:
                cmd += ["--quick"]
            try:
                with st.spinner("Extracting / training / predicting..."):
                    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
                if result.returncode:
                    st.error("Analysis failed. Check API configuration, input format and dependencies.")
                else:
                    st.session_state["last_result"] = (name, quick)
                    st.success("Analysis complete")
                    if generate_advice:
                        advice_result = subprocess.run([sys.executable, str(ROOT / "src/new_advice.py"), name], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
                        if advice_result.returncode:
                            st.warning("Prediction saved, but advice generation failed. Check your API configuration.")
                        else:
                            st.success("Mitigation advice saved")
                with st.expander("Execution log"):
                    st.code(result.stdout + "\n" + result.stderr)
            except subprocess.TimeoutExpired:
                st.error("Analysis exceeded 30 minutes.")
    if "last_result" in st.session_state:
        name, quick = st.session_state["last_result"]
        st.caption("Last successful analysis · " + ("Quick training" if quick else "Full training"))
        path = ROOT / "results/predictions" / f"{name}.csv"
        if path.exists():
            df = pd.read_csv(path)
            table(df)
            st.download_button("Download risk report", path.read_bytes(), file_name="risk_report.csv", mime="text/csv")
        show_image(ROOT / "figures/predictions" / f"{name}.png")
        advice_path = ROOT / "results/predictions" / f"advice_{name}.md"
        if advice_path.exists():
            st.subheader("LLM mitigation advice")
            st.markdown(advice_path.read_text(encoding="utf-8"))
            st.download_button("Download advice", advice_path.read_bytes(), file_name="mitigation_advice.md", mime="text/markdown")
elif page == "Research results":
    st.subheader("Full saved benchmark results")
    summary = read_json(FINAL / "summary.json")
    rows = [{"Model": k, "Spearman": v["spearman"]["mean"], "Top-5 Jaccard": v["top5_jaccard"]["mean"], "MAE": v["mae"]["mean"] if v["mae"] else None} for k,v in summary["overall_mean_over_systems"].items()]
    df = pd.DataFrame(rows).sort_values("Spearman", ascending=False)
    st.bar_chart(df.set_index("Model")["Spearman"])
    table(df)
    st.caption("Five seeds; held-out reference graph plus 30 synthetic variants per system. Target: simulated structural impact.")
    show_image(ROOT / "figures/final/extraction_overview.png")
elif page == "Fault injection":
    st.subheader("Astronomy Shop · observed functional impact")
    fault = read_json(FINAL / "fault_analysis.json")
    a,b,c = st.columns(3)
    a.metric("Component outages", fault["components_tested"])
    b.metric("Tested journeys", fault["journeys"])
    c.metric("Feature flags", len(fault["flags"]))
    st.caption("Saved Docker experiment, not a live outage test. Baseline all passed: " + str(fault["baseline_all_pass"]))
    df = pd.DataFrame([{"Component": k, "Observed impact": v} for k,v in fault["observed_impact"].items()]).sort_values("Observed impact", ascending=False)
    st.bar_chart(df.set_index("Component"))
    table(pd.DataFrame.from_dict(fault["agreement_with_observed"], orient="index").sort_values("spearman", ascending=False).reset_index(names="Method"))
    show_image(ROOT / "figures/final/fault_vs_predicted.png")
    st.warning("Hard-edge simulation performed best against observed journey failures. Structural and functional targets differ.")
