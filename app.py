import io
import streamlit as st
from pypdf import PdfReader
from docx import Document
from agent import evaluate_prd

st.set_page_config(page_title="PRD Auditor Agent", page_icon="📋", layout="wide")

st.title("📋 PRD Validation & Verification Agent")
st.caption("Upload a PRD (PDF, DOCX, or TXT) or paste it below to audit completeness, conflicts, ambiguity, and value alignment.")

def extract_text_from_file(uploaded_file) -> str:
    file_name = uploaded_file.name.lower()
    raw_bytes = uploaded_file.read()

    if file_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif file_name.endswith(".docx"):
        doc = Document(io.BytesIO(raw_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        # Also extract text inside tables (common in PRDs)
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        return "\n".join(paragraphs)

    else:  # .txt or .md
        return raw_bytes.decode("utf-8", errors="ignore")

# Input Area
uploaded_file = st.file_uploader("Upload PRD File", type=["pdf", "docx", "txt", "md"])
pasted_text = st.text_area("...or paste your PRD text directly", height=200)

if st.button("Audit PRD", type="primary"):
    prd_text = ""
    if uploaded_file is not None:
        with st.spinner(f"Reading {uploaded_file.name}..."):
            prd_text = extract_text_from_file(uploaded_file)
    elif pasted_text.strip():
        prd_text = pasted_text.strip()

    if len(prd_text.strip()) < 50:
        st.error("Please upload a valid PRD file or paste at least 50 characters of text.")
    else:
        with st.spinner("Running Validation & Verification Audit with Gemini..."):
            try:
                report = evaluate_prd(prd_text)
            except Exception as e:
                st.error(f"Error calling Gemini API: {e}")
                st.stop()

        # Top Summary Banner
        col1, col2 = st.columns([2, 1])
        with col1:
            if report.verdict == "Ready for Engineering Handoff":
                st.success(f"### Verdict: {report.verdict}")
            elif report.verdict == "Needs Product Refinement":
                st.warning(f"### Verdict: {report.verdict}")
            else:
                st.error(f"### Verdict: {report.verdict}")
            st.write(report.executive_summary)
        with col2:
            st.metric("Overall Score", f"{report.overall_score} / 100")

        st.divider()

        # Section Scores Table
        st.subheader("Section-by-Section Scores")
        st.dataframe(
            [s.model_dump() for s in report.section_scores],
            use_container_width=True,
            hide_index=True,
        )

        # Missing Sections & Conflicts
        left, right = st.columns(2)
        with left:
            st.subheader("Missing Sections")
            if report.missing_sections:
                for sec in report.missing_sections:
                    st.markdown(f"- ❌ {sec}")
            else:
                st.success("All core sections present.")

        with right:
            st.subheader("Conflicts Detected")
            if report.conflicts_detected:
                for conflict in report.conflicts_detected:
                    st.markdown(f"- ⚠️ {conflict}")
            else:
                st.success("No cross-section conflicts detected.")

        # Feature-to-Goal Mapping
        st.subheader("Feature-to-Goal Mapping (Value Alignment)")
        for item in report.feature_to_goal_mapping:
            st.markdown(f"- {item}")

        # Prioritized Findings
        st.subheader("Prioritized Findings & Recommended Fixes")
        for f in report.prioritized_findings:
            with st.expander(f"[{f.severity}] {f.id} — {f.category}: {f.issue}"):
                st.markdown(f"**PRD Reference:** `{f.prd_reference}`")
                st.markdown(f"**Recommended Fix:** {f.recommended_fix}")

        # Downloadable JSON Report
        st.download_button(
            label="Download Full Report (JSON)",
            data=report.model_dump_json(indent=2),
            file_name="prd_audit_report.json",
            mime="application/json",
        )