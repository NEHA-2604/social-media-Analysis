from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from analyzer import ContentAnalyzer
from utils import load_env_file


st.set_page_config(
    page_title="Content Analysis System",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

_ENV_OK, _ENV_MSG = load_env_file(Path(__file__).with_name(".env"))


def _apply_theme(theme: str) -> None:
    # CSS variables + a few targeted overrides.
    if theme == "dark":
        bg = "#0f172a"
        card = "linear-gradient(145deg, #1e293b, #0f172a)"
        text = "#f8fafc"
        mut = "#94a3b8"
        accent = "#3b82f6"
        border = "rgba(148,163,184,0.1)"
        shadow = "0 10px 30px rgba(0, 0, 0, 0.5)"
    else:
        bg = "#f1f5f9"
        card = "#ffffff"
        text = "#0f172a"
        mut = "#64748b"
        accent = "#2563eb"
        border = "rgba(148,163,184,0.2)"
        shadow = "0 10px 30px rgba(100, 116, 133, 0.15)"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        
        :root {{
          --app-bg: {bg};
          --app-card: {card};
          --app-text: {text};
          --app-muted: {mut};
          --app-accent: {accent};
          --app-border: {border};
          --app-shadow: {shadow};
        }}
        html, body, [class*="css"] {{
          font-family: 'Inter', sans-serif !important;
          background: var(--app-bg) !important;
          color: var(--app-text) !important;
        }}
        .stApp {{
          background: var(--app-bg) !important;
        }}
        .card {{
          background: var(--app-card);
          border: 1px solid var(--app-border);
          border-radius: 16px;
          padding: 24px;
          box-shadow: var(--app-shadow);
          transition: transform 0.2s ease, box-shadow 0.2s ease;
          margin-bottom: 1rem;
        }}
        .card:hover {{
          transform: translateY(-2px);
          box-shadow: 0 12px 40px rgba(0,0,0,0.2);
        }}
        .card h3 {{
          margin-top: 0;
          margin-bottom: 16px;
          color: var(--app-text);
          font-size: 20px;
          font-weight: 600;
          letter-spacing: -0.02em;
        }}
        .muted {{
          color: var(--app-muted);
        }}
        div[data-testid="stMetricValue"] {{
          color: var(--app-accent) !important;
          font-weight: 700 !important;
          font-size: 2.2rem !important;
          letter-spacing: -0.03em;
        }}
        div[data-testid="stMetricLabel"] {{
          font-weight: 500 !important;
          font-size: 1rem !important;
          color: var(--app-text) !important;
        }}
        .stButton>button {{
            border-radius: 8px;
            font-weight: 600;
            transition: all 0.2s;
        }}
        .stTextInput>div>div>input, .stSelectbox>div>div>div {{
            border-radius: 8px !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _to_csv_bytes(result) -> bytes:
    rows: List[Dict] = []
    payload = result.to_dict()
    rows.append(
        {
            "url": payload["url"],
            "platform": payload["platform"],
            "views": payload["metrics"]["views"],
            "likes": payload["metrics"]["likes"],
            "comments_count": payload["metrics"]["comments_count"],
            "shares": payload["metrics"]["shares"],
            "engagement_rate_percent": payload["engagement_rate_percent"],
            "engagement_score": payload["engagement_score"],
            "sentiment_positive": payload["sentiment"]["positive"],
            "sentiment_negative": payload["sentiment"]["negative"],
            "sentiment_neutral": payload["sentiment"]["neutral"],
            "top_keywords": "; ".join([f"{k}:{c}" for k, c in payload["top_keywords"]]),
        }
    )
    df = pd.DataFrame(rows)
    return df.to_csv(index=False).encode("utf-8")


def _to_pdf_bytes(result) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, "Content Analysis System - Report")
    c.setFont("Helvetica", 10)
    c.drawString(50, height - 70, f"URL: {result.url}")
    c.drawString(50, height - 85, f"Platform: {result.platform}")

    y = height - 115
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Metrics")
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Views: {result.metrics.views}")
    y -= 14
    c.drawString(50, y, f"Likes: {result.metrics.likes}")
    y -= 14
    c.drawString(50, y, f"Comments: {result.metrics.comments_count}")
    y -= 14
    c.drawString(50, y, f"Shares: {result.metrics.shares}")
    y -= 18
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Analysis")
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Engagement rate (%): {result.engagement_rate_percent}")
    y -= 14
    c.drawString(50, y, f"Engagement score (0-100): {result.engagement_score}")
    y -= 18
    c.drawString(50, y, "Sentiment distribution:")
    y -= 14
    c.drawString(70, y, f"Positive: {result.sentiment['positive']}")
    y -= 12
    c.drawString(70, y, f"Neutral: {result.sentiment['neutral']}")
    y -= 12
    c.drawString(70, y, f"Negative: {result.sentiment['negative']}")
    y -= 18

    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Top keywords")
    y -= 18
    c.setFont("Helvetica", 10)
    if result.top_keywords:
        for k, cnt in result.top_keywords[:12]:
            c.drawString(50, y, f"- {k} ({cnt})")
            y -= 14
            if y < 80:
                c.showPage()
                y = height - 60
                c.setFont("Helvetica", 10)
    else:
        c.drawString(50, y, "No keywords found.")

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()


def toggle_theme():
    st.session_state["theme"] = "light" if st.session_state["theme"] == "dark" else "dark"

if "theme" not in st.session_state:
    st.session_state["theme"] = "dark"

_apply_theme(st.session_state["theme"])


st.title("Content Analysis System")
st.caption("Paste a link, run analysis, and export sentiment + engagement insights.")


with st.sidebar:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Preferences", unsafe_allow_html=True)
    st.toggle("Dark mode", value=(st.session_state["theme"] == "dark"), on_change=toggle_theme)
    st.markdown("</div>", unsafe_allow_html=True)






analyzer = ContentAnalyzer()

with st.container():
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Input", unsafe_allow_html=True)

    url = st.text_input("Paste a URL (YouTube video / Instagram reel / website)", placeholder="https://...")
    platform = st.selectbox("Platform", ["YouTube", "Instagram", "Website", "Other"], index=0)

    colA, colB, colC = st.columns([1.2, 0.8, 0.8])
    with colA:
        analyze_clicked = st.button("Analyze", type="primary", use_container_width=True)
    with colB:
        st.write("")
    with colC:
        if st.button("Clear", use_container_width=True):
            st.session_state.pop("last_result", None)
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


if analyze_clicked and url:
    with st.spinner("Validating link and analyzing comments..."):
        result = analyzer.analyze(url, platform=platform)
        st.session_state["last_result"] = result

if "last_result" in st.session_state:
    result = st.session_state["last_result"]

    # ── DEMO DATA banner ─────────────────────────────────────────────────────
    if result.is_demo:
        st.markdown(
            """
            <div style='
                background: linear-gradient(135deg, rgba(220,38,38,0.15), rgba(234,179,8,0.12));
                border: 2px solid rgba(234,179,8,0.7);
                border-radius: 14px;
                padding: 18px 22px;
                margin: 10px 0 18px 0;
                display: flex;
                flex-direction: column;
                gap: 6px;
            '>
                <span style='font-size:1.15rem; font-weight:700; color:#fbbf24;'>
                    ⚠️&nbsp; DEMO DATA &mdash; These numbers are NOT real
                </span>
                <span style='color:#94a3b8; font-size:0.9rem; line-height:1.5;'>
                    Real data could not be fetched. Configure your credentials in
                    <code style='background:rgba(255,255,255,0.08);padding:1px 5px;
                    border-radius:4px;'>.env</code>
                    and check the <strong>Messages</strong> section below for details.
                    See the <strong>Setup Help</strong> panel in the sidebar.
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Extracted Data", unsafe_allow_html=True)

    m = result.metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Views", f"{m.views:,}")
    c2.metric("Likes", f"{m.likes:,}")
    c3.metric("Comments", f"{m.comments_count:,}")
    c4.metric("Shares (Est.)", f"{m.shares:,}")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Analysis Results", unsafe_allow_html=True)

    a1, a2, a3 = st.columns([1, 1, 1])
    a1.metric("Engagement Rate (%)", f"{result.engagement_rate_percent:.3f}")
    a2.metric("Engagement Score (0-100)", f"{result.engagement_score:.2f}")
    a3.metric("Sentiment Total", f"{sum(result.sentiment.values()):,}")

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Visualization", unsafe_allow_html=True)

    s = result.sentiment
    sentiment_fig = px.pie(
        names=["Positive", "Neutral", "Negative"],
        values=[s.get("positive", 0), s.get("neutral", 0), s.get("negative", 0)],
        title="Sentiment Distribution (Comments)",
    )
    sentiment_fig.update_traces(textposition="inside", textinfo="percent+label")
    st.plotly_chart(sentiment_fig, use_container_width=True)

    bar_fig = go.Figure()
    bar_fig.add_trace(go.Bar(name="Likes", x=["Likes"], y=[result.metrics.likes]))
    bar_fig.add_trace(go.Bar(name="Comments", x=["Comments"], y=[result.metrics.comments_count]))
    if result.metrics.shares:
        bar_fig.add_trace(go.Bar(name="Shares (Est.)", x=["Shares"], y=[result.metrics.shares]))
    bar_fig.update_layout(barmode="group", title="Engagement Metrics", xaxis_title="Metric", yaxis_title="Count")
    st.plotly_chart(bar_fig, use_container_width=True)

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Top Keywords", unsafe_allow_html=True)
    if result.top_keywords:
        df_kw = pd.DataFrame(result.top_keywords, columns=["keyword", "count"])
        st.dataframe(df_kw, use_container_width=True, hide_index=True)
    else:
        st.info("No keywords found. Try a different link.")
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Export", unsafe_allow_html=True)
    exp_col1, exp_col2 = st.columns(2)
    with exp_col1:
        csv_bytes = _to_csv_bytes(result)
        st.download_button(
            label="Export CSV",
            data=csv_bytes,
            file_name="content_analysis_results.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with exp_col2:
        pdf_bytes = _to_pdf_bytes(result)
        st.download_button(
            label="Export PDF",
            data=pdf_bytes,
            file_name="content_analysis_report.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

    if result.warnings or result.errors:
        st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown("### Messages", unsafe_allow_html=True)
        if result.warnings:
            st.warning("\n".join(result.warnings))
        if result.errors:
            st.error("\n".join(result.errors))
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown("### Comments Sample (used for analysis)", unsafe_allow_html=True)
    if result.comments_sample:
        for c in result.comments_sample[:10]:
            st.write(f"- {c}")
    else:
        st.info("No comments extracted.")
    st.markdown("</div>", unsafe_allow_html=True)

