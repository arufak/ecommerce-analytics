"""
Build a self-contained HTML KPI dashboard from the warehouse's semantic views.

Every number comes from a SQL view in sql/02_semantic.sql.
Output: reports/dashboard.html (charts embedded, opens in any browser)

Usage:
    python src/dashboard.py
"""
import base64
import io
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "warehouse.db"
OUT = ROOT / "reports" / "dashboard.html"

BLUE, PURPLE, GREY, INK = "#3B82C4", "#6D4FD8", "#B8BEC8", "#1F2430"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GREY,
    "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
})


def q(con, sql) -> pd.DataFrame:
    return pd.read_sql_query(sql, con)


def fig_to_img(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def chart_daily(daily):
    fig, ax1 = plt.subplots(figsize=(7.5, 3))
    days = pd.to_datetime(daily.day)
    ax1.plot(days, daily.total_sales, color=BLUE, lw=0.8, alpha=0.35)
    ax1.plot(days, daily.total_sales.rolling(7, min_periods=1).mean(), color=BLUE, lw=2,
             label="Total sales, 7-day avg ($)")
    ax1.set_ylabel("Total sales ($)")
    ax2 = ax1.twinx()
    ax2.plot(days, daily.sessions.rolling(7, min_periods=1).mean(), color=PURPLE, lw=1.5, ls="--",
             label="Sessions, 7-day avg")
    ax2.set_ylabel("Sessions")
    ax2.spines["top"].set_visible(False)
    ax1.set_title("Daily sales and sessions", loc="left", fontweight="bold")
    fig.legend(loc="upper right", bbox_to_anchor=(0.88, 0.88), frameon=False)
    fig.autofmt_xdate()
    return fig_to_img(fig)


def chart_funnel(funnel):
    fig, ax = plt.subplots(figsize=(5, 3))
    pct = 100 * funnel.n / funnel.n.iloc[0]
    bars = ax.barh(funnel.stage[::-1], pct[::-1], color=BLUE)
    for b, p in zip(bars, pct[::-1]):
        ax.text(b.get_width() + 1, b.get_y() + b.get_height() / 2, f"{p:.1f}%", va="center")
    ax.set_xlim(0, 115)
    ax.set_xlabel("% of sessions")
    ax.set_title("Conversion funnel", loc="left", fontweight="bold")
    return fig_to_img(fig)


def chart_sources(src):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.5, 3), sharey=True)
    labels = src.traffic_source.str.replace("_", " ")[::-1]
    colors = [PURPLE if s == "meta_paid" else BLUE for s in src.traffic_source[::-1]]
    a1.barh(labels, src.share_of_sessions_pct[::-1], color=colors)
    a1.set_title("Share of sessions (%)", fontsize=10)
    a2.barh(labels, src.conversion_rate_pct[::-1], color=colors)
    a2.set_title("Conversion rate (%)", fontsize=10)
    for ax, col in ((a1, "share_of_sessions_pct"), (a2, "conversion_rate_pct")):
        for i, v in enumerate(src[col][::-1]):
            ax.text(v, i, f" {v:.1f}", va="center", fontsize=8)
    fig.suptitle("Traffic vs. conversion by source", x=0.02, ha="left", fontweight="bold")
    fig.tight_layout()
    return fig_to_img(fig)


def chart_products(prod):
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.barh(prod.product_name[::-1], prod.share_pct[::-1], color=BLUE)
    for i, v in enumerate(prod.share_pct[::-1]):
        ax.text(v + 0.5, i, f"{v:.0f}%", va="center")
    ax.set_xlabel("% of product sales")
    ax.set_title("Sales mix by product", loc="left", fontweight="bold")
    return fig_to_img(fig)


def chart_creatives(ads):
    fig, axes = plt.subplots(1, 3, figsize=(11, 2.8))
    names = ["A: Video", "B: Carousel"]
    for ax, col, title in zip(axes, ["ctr_pct", "cost_per_purchase", "roas"],
                              ["CTR (%)", "Cost per purchase ($)", "ROAS"]):
        ax.bar(names, ads[col], color=[BLUE, PURPLE])
        ax.set_title(title, fontsize=10)
        for i, v in enumerate(ads[col]):
            ax.text(i, v, f"{v:,.2f}", ha="center", va="bottom", fontsize=8)
    fig.suptitle("Meta ad creative comparison", x=0.02, ha="left", fontweight="bold")
    fig.tight_layout()
    return fig_to_img(fig)


def chart_cohorts(coh):
    pivot = coh.pivot(index="cohort_month", columns="month_offset", values="retention_pct")
    sizes = coh.groupby("cohort_month").cohort_size.first()
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.imshow(pivot.values, cmap="Blues", vmin=0, vmax=40, aspect="auto")
    for i in range(pivot.shape[0]):
        for j in range(pivot.shape[1]):
            v = pivot.values[i, j]
            if v == v:  # not NaN
                ax.text(j, i, f"{v:.0f}%", ha="center", va="center",
                        color="white" if v > 30 else INK, fontsize=9)
    ax.set_xticks(range(pivot.shape[1]), [f"Month {c}" for c in pivot.columns])
    ax.set_yticks(range(pivot.shape[0]), [f"{m} (n={sizes[m]})" for m in pivot.index])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("Customer cohort retention", loc="left", fontweight="bold")
    return fig_to_img(fig)


def chart_sell_through(inv):
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.barh(inv.product_name[::-1], inv.sell_through_pct[::-1], color=BLUE)
    for i, v in enumerate(inv.sell_through_pct[::-1]):
        ax.text(v + 1, i, f"{v:.0f}%", va="center")
    ax.set_xlim(0, 110)
    ax.set_xlabel("% of first production run sold")
    ax.set_title("Inventory sell-through", loc="left", fontweight="bold")
    return fig_to_img(fig)


def chart_monthly(m):
    fig, ax = plt.subplots(figsize=(7.5, 3))
    x = range(len(m))
    w = 0.38
    ax.bar([i - w / 2 for i in x], m.contribution_before_ads, w, color=BLUE, label="Contribution before ads")
    ax.bar([i + w / 2 for i in x], m.ad_spend, w, color=PURPLE, label="Ad spend")
    ax.set_xticks(list(x), m.month)
    ax.set_ylabel("$")
    ax.legend(frameon=False)
    ax.set_title("Monthly contribution margin vs. ad spend", loc="left", fontweight="bold")
    return fig_to_img(fig)


def insights(k, src, ch, ads, daily):
    paid = src[src.traffic_source == "meta_paid"].iloc[0]
    organic = src[src.traffic_source != "meta_paid"]
    org_conv = 100 * organic.orders.sum() / organic.sessions.sum()
    first_week = daily.head(7).total_sales.sum() / daily.total_sales.sum() * 100
    best = ads.sort_values("roas", ascending=False).iloc[0]
    pos = ch[ch.sales_channel == "pos"].share_pct.iloc[0] if (ch.sales_channel == "pos").any() else 0
    return [
        f"Paid Meta ads brought <b>{paid.share_of_sessions_pct:.0f}%</b> of traffic but converted at "
        f"<b>{paid.conversion_rate_pct:.2f}%</b>, versus <b>{org_conv:.2f}%</b> for all other sources combined "
        f"(about {org_conv / paid.conversion_rate_pct:.1f}× higher).",
        f"Overall ROAS was <b>{k.roas:.2f}</b>; the <b>{best.ad_name.split(' - ')[1]}</b> creative had the best "
        f"return ({best.roas:.2f}), with a click-through rate of {best.ctr_pct:.2f}% and "
        f"{int(best.purchases)} purchases.",
        f"The biggest funnel drop is at add-to-cart: only <b>{k.add_to_cart_pct:.1f}%</b> of sessions added an item.",
        f"Launch week produced <b>{first_week:.0f}%</b> of the period's sales; the in-person pop-ups added "
        f"<b>{pos:.0f}%</b>.",
        f"<b>{k.returning_customer_pct:.0f}%</b> of orders came from returning customers.",
        f"Ads are profitable on a margin basis: platform ROAS of <b>{k.roas:.2f}</b> beats the break-even ROAS of "
        f"<b>{k.breakeven_roas:.2f}</b> implied by a {k.gross_margin_pct:.0f}% gross margin.",
        f"CLV:CAC is <b>{k.clv_to_cac:.1f}:1</b> after 90 days, above the common 3:1 benchmark. "
        f"Each order contributes about <b>${k.contribution_margin_per_order:.2f}</b> after product, shipping, fees and ads.",
        f"Cart abandonment is <b>{k.cart_abandonment_pct:.0f}%</b>; about {100 - k.checkout_completion_pct:.0f}% of "
        f"shoppers who reach checkout leave without paying.",
    ]


def main():
    with sqlite3.connect(DB_PATH) as con:
        k = q(con, "SELECT * FROM kpi_summary").iloc[0].copy()
        daily = q(con, "SELECT * FROM daily_kpis")
        funnel = q(con, "SELECT * FROM funnel ORDER BY step")
        src = q(con, "SELECT * FROM source_performance")
        ch = q(con, "SELECT * FROM channel_sales")
        prod = q(con, "SELECT * FROM product_sales")
        ads = q(con, "SELECT * FROM ad_creative_performance ORDER BY ad_name")
        adv = q(con, "SELECT * FROM kpi_advanced").iloc[0]
        coh = q(con, "SELECT * FROM cohort_retention")
        inv = q(con, "SELECT * FROM inventory_sell_through")
        monthly = q(con, "SELECT * FROM monthly_kpis")
    k = pd.concat([k, adv])
    k["add_to_cart_pct"] = 100 * funnel.n.iloc[1] / funnel.n.iloc[0]

    tiles = [
        ("Total sales", f"${k.total_sales:,.0f}"), ("Orders", f"{int(k.orders)}"),
        ("Avg order value", f"${k.avg_order_value:,.2f}"), ("Sessions", f"{int(k.sessions):,}"),
        ("Conversion rate", f"{k.conversion_rate_pct:.2f}%"), ("Returning customers", f"{k.returning_customer_pct:.0f}%"),
        ("Ad spend", f"${k.ad_spend:,.0f}"), ("ROAS", f"{k.roas:.2f}"),
        ("Cost per purchase", f"${k.cost_per_purchase:,.2f}"), ("Fulfillment rate", f"{k.fulfillment_rate_pct:.0f}%"),
    ]
    adv_tiles = [
        ("Revenue per session", f"${k.revenue_per_session:.2f}"), ("Cart abandonment", f"{k.cart_abandonment_pct:.0f}%"),
        ("Blended CAC", f"${k.blended_cac:.2f}"), ("MER (blended ROAS)", f"{k.mer:.1f}"),
        ("Break-even ROAS", f"{k.breakeven_roas:.2f}"), ("Gross margin", f"{k.gross_margin_pct:.0f}%"),
        ("Contribution / order", f"${k.contribution_margin_per_order:.2f}"), ("CLV : CAC", f"{k.clv_to_cac:.1f} : 1"),
        ("Return rate", f"{k.return_rate_pct:.1f}%"), ("Avg days to ship", f"{k.avg_days_to_ship:.1f}"),
        ("CPM", f"${k.cpm:.2f}"), ("Units per order", f"{k.units_per_transaction:.2f}"),
        ("Discount rate", f"{k.discount_rate_pct:.1f}%"), ("Paid revenue share", f"{k.paid_revenue_share_pct:.0f}%"),
        ("Days between orders", f"{k.avg_days_between_orders:.0f}"),
    ]
    tile = lambda a, b: f'<div class="tile"><div class="lbl">{a}</div><div class="val">{b}</div></div>'
    tiles_html = "".join(tile(a, b) for a, b in tiles)
    adv_html = "".join(tile(a, b) for a, b in adv_tiles)
    ins_html = "".join(f"<li>{t}</li>" for t in insights(k, src, ch, ads, daily))

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>E-commerce Launch KPI Dashboard</title>
<style>
 body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; color:{INK}; background:#F6F7F9;
        margin:0; padding:32px; }}
 .wrap {{ max-width:1100px; margin:auto; }}
 h1 {{ margin:0 0 4px; font-size:24px; }}
 h2 {{ font-size:15px; margin:8px 0 10px; color:#3A4150; }}
 .sub {{ color:#5B6270; margin-bottom:12px; }}
 .note {{ background:#FFF7E0; border:1px solid #F1D27A; border-radius:8px; padding:8px 12px;
         font-size:13px; margin-bottom:20px; }}
 .tiles {{ display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:20px; }}
 .tile, .card {{ background:#fff; border:1px solid #E3E6EB; border-radius:10px; padding:14px; }}
 .lbl {{ font-size:12px; color:#5B6270; }} .val {{ font-size:22px; font-weight:600; margin-top:4px; }}
 .grid {{ display:grid; grid-template-columns:1.5fr 1fr; gap:16px; margin-bottom:16px; }}
 img {{ width:100%; }}
 ul {{ margin:6px 0 0; padding-left:20px; line-height:1.6; }}
 @media (max-width:800px) {{ .tiles {{ grid-template-columns:repeat(2,1fr); }} .grid {{ grid-template-columns:1fr; }} }}
</style></head><body><div class="wrap">
<h1>E-commerce Launch KPI Dashboard</h1>
<div class="sub">First 90 days after launch · Shopify orders, sessions and Meta Ads · SQL warehouse → Python</div>
<div class="note">Built on my company's real data; published with synthetic data for confidentiality.</div>
<h2>Sales &amp; traffic</h2>
<div class="tiles">{tiles_html}</div>
<h2>Efficiency, profitability &amp; customers</h2>
<div class="tiles">{adv_html}</div>
<div class="card" style="margin-bottom:16px"><b>Key findings</b><ul>{ins_html}</ul></div>
<div class="grid"><div class="card"><img src="{chart_daily(daily)}" alt="Daily sales and sessions"></div>
<div class="card"><img src="{chart_funnel(funnel)}" alt="Conversion funnel"></div></div>
<div class="grid"><div class="card"><img src="{chart_sources(src)}" alt="Traffic source performance"></div>
<div class="card"><img src="{chart_products(prod)}" alt="Product sales mix"></div></div>
<div class="card" style="margin-bottom:16px"><img src="{chart_creatives(ads)}" alt="Ad creative comparison"></div>
<div class="grid"><div class="card"><img src="{chart_monthly(monthly)}" alt="Monthly contribution vs ad spend"></div>
<div class="card"><img src="{chart_cohorts(coh)}" alt="Cohort retention"></div></div>
<div class="grid"><div class="card"><b>KPI definitions</b><p style="font-size:13px;line-height:1.5">
<b>MER</b> = total revenue ÷ ad spend. <b>Break-even ROAS</b> = 1 ÷ gross margin. <b>Contribution / order</b> =
(net sales − refunds − product cost + shipping charged − shipping cost − payment fees − ad spend) ÷ orders.
<b>CLV (90-day)</b> = net AOV × orders per customer × gross margin. <b>Blended CAC</b> = ad spend ÷ new customers.
Full definitions in docs/KPI_DEFINITIONS.md.</p></div>
<div class="card"><img src="{chart_sell_through(inv)}" alt="Inventory sell-through"></div></div>
</div></body></html>"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html)
    print(f"dashboard written to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
