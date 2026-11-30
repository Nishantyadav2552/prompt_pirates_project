"""Minimal Streamlit demo for R1 comparison and R2 grounded Q&A."""

import os

import httpx
import plotly.graph_objects as go
import streamlit as st


API_BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def api_get(path: str):
    with httpx.Client(timeout=15) as client:
        response = client.get(f"{API_BASE}{path}")
        response.raise_for_status()
        return response.json()


def api_post(path: str, payload: dict, timeout: int = 120):
    with httpx.Client(timeout=timeout) as client:
        response = client.post(f"{API_BASE}{path}", json=payload)
        response.raise_for_status()
        return response.json()


@st.cache_data(ttl=60)
def load_options():
    return api_get("/api/options")


def show_citations(citations):
    if not citations:
        return
    st.markdown("#### Sources")
    for item in citations:
        pages = ", ".join(str(page) for page in item["pdf_pages"])
        printed = ", ".join(item.get("printed_pages", []))
        label = f'{item["company_name"]} — {item["report_name"]}, PDF page {pages}'
        if printed:
            label += f" (printed {printed})"
        with st.expander(label):
            st.write(item["source_excerpt"])
            if item.get("section_path"):
                st.caption("Section: " + " › ".join(item["section_path"]))
            if item.get("source_url"):
                st.link_button("Open report", item["source_url"])


st.set_page_config(page_title="Annual Report Intelligence", layout="wide")
st.title("TCS · Infosys · HCLTech Annual Report Intelligence")
st.caption("Answers and values use annual-report evidence only.")

try:
    OPTIONS = load_options()
except Exception as exc:
    st.error(f"Backend is unavailable. Start FastAPI first. ({type(exc).__name__})")
    st.stop()

comparison_tab, question_tab = st.tabs(["Financial comparison", "Grounded Q&A"])

with comparison_tab:
    st.subheader("R1 — Three-company comparison")
    company_labels = {"tcs": "TCS", "infosys": "Infosys", "hcltech": "HCLTech"}
    companies = st.multiselect(
        "Companies (select all three for R1)",
        [item for item in OPTIONS["companies"]],
        default=[item for item in OPTIONS["companies"]],
        format_func=lambda item: company_labels.get(item, item),
    )
    metric_by_name = {item["canonical_name"]: item["metric_id"] for item in OPTIONS["metrics"]}
    metric_name = st.selectbox("Metric", list(metric_by_name))
    period = st.text_input("Financial period", OPTIONS.get("default_period", "FY2025"))
    scope = st.selectbox("Reporting scope", ["consolidated", "standalone", "segment", "unknown"])

    if st.button("Build comparison", type="primary", use_container_width=True):
        if len(companies) != 3:
            st.warning("Select TCS, Infosys and HCLTech to build the required comparison.")
        else:
            try:
                with st.spinner("Loading verified financial facts…"):
                    result = api_post(
                        "/api/comparison",
                        {"company_ids": companies, "metric_id": metric_by_name[metric_name], "financial_period": period, "reporting_scope": scope},
                        timeout=30,
                    )
                if result["status"] == "success":
                    comparison = result["comparison"]
                    points = comparison["points"]
                    suffix = "%" if comparison.get("unit") == "percent" else ""
                    figure = go.Figure(
                        go.Bar(
                            x=[item["company_name"] for item in points],
                            y=[float(item["value"]) for item in points],
                            text=[f'{item["value"]}{suffix}' for item in points],
                            textposition="auto",
                        )
                    )
                    unit_label = " ".join(filter(None, [comparison.get("currency"), comparison.get("scale"), comparison.get("unit")]))
                    figure.update_layout(title=f'{comparison["metric"]["canonical_name"]} · {comparison["financial_period"]} · {comparison["reporting_scope"]}', yaxis_title=unit_label)
                    st.plotly_chart(figure, use_container_width=True)
                    st.caption(f"Unit: {unit_label or 'not specified'} · Period: {comparison['financial_period']} · Scope: {comparison['reporting_scope']}")
                    show_citations(comparison["citations"])
                else:
                    message = result.get("message") or "Comparison data is unavailable."
                    (st.warning if result["status"] == "partial" else st.error)(message)
                    if result.get("missing"):
                        st.write("Missing:", ", ".join(result["missing"]))
                    show_citations(result.get("citations", []))
            except httpx.HTTPStatusError as exc:
                st.error(f"Backend error: {exc.response.text}")
            except Exception as exc:
                st.error(f"Could not load comparison: {type(exc).__name__}")

with question_tab:
    st.subheader("R2 — Grounded annual-report Q&A")
    question = st.text_area("Question", placeholder="How do TCS, Infosys and HCLTech describe responsible AI governance?")
    if st.button("Ask reports", type="primary", use_container_width=True):
        if not question.strip():
            st.warning("Enter a question.")
        else:
            try:
                with st.spinner("Searching annual reports…"):
                    result = api_post("/api/questions", {"question": question.strip()})
                if result["status"] == "system_error":
                    st.error(result["answer"])
                elif result["status"] == "not_found":
                    st.warning(result["answer"])
                else:
                    st.markdown(result["answer"])
                    if result["status"] == "partial":
                        st.warning("Partial answer — some requested evidence was not found.")
                show_citations(result.get("citations", []))
                if result.get("evidence"):
                    st.markdown("#### Supporting evidence")
                    for item in result["evidence"]:
                        with st.expander(f'{item["company_id"].upper()} · {item["content_type"]} · PDF page {", ".join(map(str, item["pdf_pages"]))}'):
                            st.write(item["content"])
                            if item.get("asset_path"):
                                st.caption("Visual asset: " + item["asset_path"])
            except httpx.HTTPStatusError as exc:
                st.error(f"Backend error: {exc.response.text}")
            except Exception as exc:
                st.error(f"Question failed: {type(exc).__name__}")
