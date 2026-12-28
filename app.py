"""CommerceIQ interactive analysis. Run with python -m streamlit run app.py."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from commerceiq import FIRST, LAST
from commerceiq import analytics as a
from commerceiq.settings import read_settings
from commerceiq.storage import MIME, WORKBOOK, read_report

st.set_page_config(page_title="CommerceIQ | Olist", page_icon="📊", layout="wide")
st.markdown(
    """<style>
.block-container{padding-top:3rem;padding-bottom:3rem;max-width:1550px}
[data-testid=stSidebar]{background:#ebf1f2;border-right:1px solid #d7e4e6}
[data-testid=stMetric]{background:#fff;border:1px solid #deeaed;padding:15px 18px;border-radius:14px}
[data-testid=stMetricValue]{font-weight:620;letter-spacing:-.6px;font-size:clamp(1.3rem,2.1vw,2rem)}
h1,h2,h3{letter-spacing:-.04em}
.kicker{color:#00786a;font-weight:700;letter-spacing:.14em;font-size:.78rem}
</style>""",
    unsafe_allow_html=True,
)
TEAL = "#067d71"
NAVY = "#173844"
GOLD = "#ba7414"


@st.cache_resource(show_spinner="Checking the snapshot…", ttl=900)
def facts(cache_key, _settings):
    if _settings.database:
        from commerceiq.database import read_database

        return read_database(_settings.database)
    return a.load()


def fmt(v):
    return "—" if pd.isna(v) else f"{v:,}"


def cash(v):
    if pd.isna(v):
        return "—"
    return f"R$ {v / 1e8:,.2f}M" if v >= 1e8 else f"R$ {v / 100:,.2f}"


def pct(v):
    return "—" if pd.isna(v) else f"{v:.2%}"


def kpis(*pairs):
    for col, (label, value) in zip(st.columns(len(pairs)), pairs, strict=True):
        col.metric(label, value)


def chart(fig, h=355):
    fig.update_layout(
        height=h,
        margin=dict(l=42, r=28, t=30, b=38),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial", color=NAVY),
        hovermode="closest",
        legend=dict(orientation="h", yanchor="bottom", y=1),
        xaxis_title=None,
        yaxis_title=None,
    )
    fig.update_yaxes(gridcolor="#e4eaec", automargin=True)
    fig.update_xaxes(automargin=True)
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False, "scrollZoom": False}, theme=None)


def bars(df, label, value="gmv", n=10, currency=True):
    frame = df.nlargest(n, value).sort_values(value).copy()
    frame[label] = frame[label].astype(str)
    if currency:
        frame[value] = frame[value] / 100
    fig = px.bar(frame, y=label, x=value, orientation="h", color_discrete_sequence=[TEAL])
    fig.update_traces(hovertemplate="%{y} · " + ("R$ " if currency else "") + "%{x:,.2f}<extra></extra>")
    fig.update_yaxes(type="category")
    chart(fig, max(270, len(frame) * 32 + 50))


def table(df, filename):
    view = df.copy()
    for col in ("gmv", "freight", "paid", "monetary", "gap", "aov"):
        if col in view:
            view[col + "_brl"] = view.pop(col) / 100
    for col in ("growth", "ontime", "share", "cumulative", "low", "validation_wape", "test_wape", "yoy"):
        if col in view:
            view[col + "_pct"] = 100 * view.pop(col)
    front = [
        k
        for k in (
            "month",
            "category",
            "product_key",
            "seller_key",
            "state",
            "speed",
            "method",
            "segment",
            "gmv_brl",
            "orders",
            "growth_pct",
            "yoy_pct",
            "share_pct",
            "ontime_pct",
        )
        if k in view
    ]
    view = view[front + [k for k in view if k not in front]].round(4)
    st.dataframe(view, hide_index=True, width="stretch", height=min(400, len(view) * 36 + 40))
    st.download_button(
        "Download table · CSV",
        view.to_csv(index=False).encode("utf-8-sig"),
        file_name="commerceiq_" + filename + ".csv",
        mime="text/csv",
        key="export_" + filename,
    )


@st.cache_data(ttl=900, show_spinner=False)
def report_bytes(cache_key, _store):
    return read_report(_store)


try:
    settings = read_settings()
    use_db = bool(settings.database)
    o, items, pay = facts(settings.cache_key, settings)
except Exception:
    st.error(
        "Source unavailable. Check the Postgres connection and import, or restore the files in data/."
    )
    st.stop()
with st.sidebar:
    st.markdown("## Commerce:green[IQ]")
    st.caption("OLIST   /   BRAZIL   /   BRL")
    page = st.radio(
        "Workspace",
        [
            "Executive overview",
            "Products & sellers",
            "Customers & cohorts",
            "Markets & delivery",
            "Payment mix",
            "Demand forecast",
            "Data quality",
        ],
        label_visibility="collapsed",
    )
    st.divider()
    if page != "Demand forecast":
        start, end = st.select_slider("Purchase window", options=a.MONTHS, value=(FIRST, LAST))
        region = st.selectbox("Region", ["Brazil", *sorted(o.region.unique())])
        states = st.multiselect(
            "Destination state",
            sorted(o.state.unique() if region == "Brazil" else o[o.region.eq(region)].state.unique()),
            placeholder="All states",
        )
    else:
        start, end, region, states = FIRST, LAST, "Brazil", []
        st.caption("Fixed 19-month national series for comparable rolling backtests.")
    st.divider()
    st.caption("PostgreSQL · 15 min cache" if use_db else "Bundled data · Olist v2")
    try:
        workbook = (
            report_bytes(settings.cache_key, settings.storage)
            if settings.storage
            else WORKBOOK.read_bytes()
        )
    except Exception:
        st.error("Excel report unavailable. Check the storage endpoint and the published workbook.")
    else:
        if settings.storage:
            st.caption("Object Storage · verified Excel report")
        st.download_button(
            "Full report · Excel",
            workbook,
            file_name=WORKBOOK.name,
            mime=MIME,
        )
    st.caption(
        "Historical marketplace records. [Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)"
    )
x = a.selection(o, start, end, region, states)
d = a.completed(x)
h = a.headline(x)
st.markdown(
    '<div class="kicker">COMMERCEIQ &nbsp; / &nbsp; MARKETPLACE ANALYTICS</div>', unsafe_allow_html=True
)
st.title(page)
st.caption(
    f"{region}   ·   {', '.join(states) or 'All states'}   ·   {start} to {end}   ·   Brazilian reais   ·   Historical snapshot"
)
if d.empty and page != "Data quality":
    st.warning("No delivered orders in this selection. Widen the period or clear the state filter.")
    st.stop()

if page == "Executive overview":
    kpis(
        ("Delivered GMV", cash(h["gmv"])),
        ("Delivered orders", fmt(h["orders"])),
        ("Mean basket", cash(h["aov"])),
        ("On time", pct(h["ontime"])),
    )
    st.caption(
        f"GMV counts delivered item prices by purchase date. Freight ({cash(h['freight'])}) is separate. The dataset lacks costs and marketplace fees."
    )
    trend = a.monthly(x, start, end)
    trend["yoy"] = trend.gmv.div(trend.gmv.shift(12).replace(0, float("nan"))) - 1
    cats = a.assortment(d, items)
    left, right = st.columns([1.5, 1])
    with left, st.container(border=True):
        st.subheader("Monthly value")
        fig = go.Figure(
            go.Scatter(
                x=trend.month,
                y=trend.gmv / 100,
                mode="lines+markers",
                line=dict(color=TEAL, width=3),
                fill="tozeroy",
                fillcolor="rgba(2,125,113,.10)",
                hovertemplate="%{x} · R$ %{y:,.2f}<extra></extra>",
            )
        )
        fig.update_xaxes(type="category", nticks=7)
        chart(fig, 310)
    with right, st.container(border=True):
        st.subheader("Leading categories")
        bars(cats, "category", n=8)
    peak = trend.loc[trend.gmv.idxmax()]
    st.info(
        f"Peak month • {peak.month} generated {cash(peak.gmv)}. The top five categories represent {pct(cats.head(5).share.sum())} of selected value."
    )
    st.subheader("Monthly scorecard")
    st.caption("Growth and year-over-year rates use only months inside the selected window.")
    table(trend, "monthly")

elif page == "Products & sellers":
    group = st.radio("Group by", ["Category", "Product", "Seller"], horizontal=True)
    key = {"Category": "category", "Seller": "seller_key", "Product": "product_key"}.get(
        group, "category"
    )
    mix = a.assortment(d, items, key)
    kpis(
        ("Groups", fmt(len(mix))),
        ("Items", fmt(h["units"])),
        ("Mean item value", cash(h["gmv"] / h["units"])),
        ("Top 10 share", pct(mix.share.head(10).sum())),
    )
    st.caption(
        "Grouped by delivered item. A basket can span multiple groups. Product and seller IDs are anonymised."
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Top ten by value")
        bars(mix, key)
    with right:
        st.subheader("Cumulative share")
        points = sorted({*range(0, len(mix), max(1, len(mix) // 500)), len(mix) - 1})
        curve = mix.iloc[points]
        fig = px.line(
            x=curve.index + 1, y=curve.cumulative, markers=len(mix) < 20, color_discrete_sequence=[TEAL]
        )
        fig.add_hline(y=0.8, line_dash="dot", line_color=GOLD)
        fig.update_yaxes(tickformat=".0%")
        chart(fig)
    needle = st.text_input("Find a category or key")
    table(mix[mix[key].astype(str).str.contains(needle, case=False, regex=False)], "assortment")

elif page == "Customers & cohorts":
    seg = a.segments(d, end)
    kpis(
        ("Buyers", fmt(h["buyers"])),
        ("Repeat buyers", fmt(h["repeaters"])),
        ("Repeat rate", pct(h["repeat"])),
        ("GMV per buyer", cash(h["gmv"] / h["buyers"])),
    )
    st.subheader("Buyer segments")
    st.caption(
        "Recent means within 90 days of the window end. Repeat buyers have two or more orders. High value is the upper spend quartile among all buyers in scope."
    )
    bars(seg, "segment", "buyers", currency=False)
    table(seg, "segments")
    st.subheader("Retention by first observed purchase")
    c = a.cohorts(d, end)
    if c.shape[1] > 1:
        rates = c.iloc[:, 1:].div(c[0], axis=0)
        rates.columns = ["M+" + str(v) for v in rates.columns]
        st.caption(
            "Each cell shows the share returning that month. Empty cells fall beyond the reporting window. M+0 is excluded from the heatmap."
        )
        fig = px.imshow(
            rates,
            aspect="auto",
            color_continuous_scale=["#e9f6f5", TEAL],
            text_auto=".1%",
            labels=dict(color="Return rate"),
        )
        fig.update_layout(coloraxis_colorbar_tickformat=".1%")
        fig.update_yaxes(type="category")
        chart(fig, max(250, len(rates) * 33))
        table(c.reset_index().rename(columns={0: "initial_buyers"}).rename(columns=str), "cohort_counts")
    else:
        st.info("Select two or more active months to observe return visits.")

elif page == "Markets & delivery":
    states_df = a.breakdown(d, "state")
    speed = a.delivery(d)
    kpis(
        ("States", fmt(len(states_df))),
        ("On-time share", pct(h["ontime"])),
        ("Late orders", fmt(h["late"])),
        ("Missing dates", fmt(h["orders"] - h["timed"])),
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Value by destination")
        bars(states_df, "state")
    with right:
        st.subheader("Delivery reliability")
        if h["timed"]:
            fig = px.scatter(
                states_df.dropna(subset=["ontime"]),
                x="cycle",
                y="ontime",
                size="timed",
                hover_name="state",
                text=states_df.dropna(subset=["ontime"]).state.where(
                    states_df.orders.rank(ascending=False) <= 5, ""
                ),
                size_max=38,
                color_discrete_sequence=[TEAL],
            )
            fig.update_traces(textposition="top center")
            fig.update_yaxes(tickformat=".0%", range=[0, 1.12])
            chart(fig)
            st.caption("Median days to arrival vs on-time rate. Circle area shows measured orders.")
    st.subheader("Review scores by delivery outcome")
    st.caption(
        "Low scores are 1–2 stars among rated orders. Association alone cannot establish causation."
    )
    if len(speed):
        table(speed, "service")
    table(states_df, "markets")

elif page == "Payment mix":
    pm = a.payment_mix(d, pay)
    paid = d.paid.sum()
    kpis(
        ("Recorded payments", cash(paid)),
        ("Payment entries", fmt(int(pm.entries.sum()))),
        ("Split payments", fmt(int(d.payment_count.gt(1).sum()))),
        ("Tender types", fmt(len(pm))),
    )
    st.caption(
        "Includes freight. Split payments count toward each method used. Recorded amounts can differ from basket totals."
    )
    bars(pm, "method", "paid")
    table(pm, "payments")

elif page == "Demand forecast":
    scores, path, winner = a.forecast(x)
    v = scores.loc[scores.model.eq(winner)].iloc[0]
    kpis(
        ("August 2018 outlook", cash(path.predicted.iloc[-1] * 100)),
        ("Model", winner),
        ("Validation WAPE", pct(v.validation_wape)),
        ("Holdout WAPE", pct(v.test_wape)),
    )
    st.caption(
        "One-step estimates for placed merchandise, including eventual cancellations. Omitting later delivery status reduces look-ahead bias."
    )
    fig = go.Figure()
    for key, color in [("actual", TEAL), ("predicted", GOLD)]:
        fig.add_trace(
            go.Scatter(
                x=path.month,
                y=path[key],
                name=key.title(),
                mode="lines+markers",
                line=dict(color=color, width=3),
            )
        )
    fig.update_xaxes(type="category")
    chart(fig)
    st.info(
        "The three-month mean won validation. The previous-month baseline beat it on the four holdout months. Keep the baseline in the next evaluation."
    )
    st.caption(
        "July 2017 – March 2018 validation. April – July 2018 holdout. WAPE = sum of absolute errors / sum of actuals. MAE in BRL."
    )
    table(scores, "models")
    table(path, "predictions")

else:
    kpis(
        ("Placed orders", fmt(len(x))),
        ("Delivered", fmt(len(d))),
        ("Unrated deliveries", fmt(h["orders"] - h["rated"])),
        ("Payment exceptions", fmt(int((d.paid != d.gmv + d.freight).sum()))),
    )
    st.subheader("Order status coverage")
    table(x.groupby("status").size().reset_index(name="orders"), "status")
    st.subheader("Differences in source amounts")
    st.caption(
        "Difference = recorded payments − item prices − freight. These are source exceptions, not evidence of fraud. No amounts are overwritten."
    )
    audit = d[["order_key", "month", "state", "gmv", "freight", "paid"]].copy()
    audit["gap"] = audit.paid - audit.gmv - audit.freight
    table(audit[audit.gap.ne(0)].sort_values("gap", key=abs, ascending=False), "exceptions")
    st.caption(
        "Full snapshot coverage · "
        + str(o.purchased.min().date())
        + " through "
        + str(o.purchased.max().date())
        + ". Sparse boundary months are excluded from standard analysis."
    )
