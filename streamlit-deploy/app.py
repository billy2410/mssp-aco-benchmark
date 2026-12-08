"""
ACO Benchmark — internal analytics tool.

Public CMS data only (Shared Savings Program Public-Use Files + ACO
Participants). No PHI, no claims-level data, no proprietary inputs.

Run:
    streamlit run app.py

Environment (or .streamlit/secrets.toml):
    ANTHROPIC_API_KEY   required for narrative generation
    APP_PASSWORD        optional access gate
    ACO_MODEL           optional model override
"""
from __future__ import annotations

import html
import importlib
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

import engine

# Streamlit Cloud re-runs this script after a push but keeps the engine module it first
# imported, so new engine code or data files were ignored until the app was rebooted.
# Fingerprint them and reload the engine whenever they change.
_ENGINE_FILES = [Path(engine.__file__), *sorted(Path(engine.DATA).glob("*.json"))]
ENGINE_SIGNATURE = "|".join(f"{f.name}:{f.stat().st_mtime_ns}:{f.stat().st_size}"
                            for f in _ENGINE_FILES if f.exists())
# An engine without a fingerprint was imported by an older version of this script, so its
# code may be stale too: reload it once.
if getattr(engine, "_signature", None) != ENGINE_SIGNATURE:
    engine = importlib.reload(engine)
engine._signature = ENGINE_SIGNATURE

HERE = Path(__file__).resolve().parent
PROMPTS = HERE / "prompts"

# Streamlit raises if no secrets.toml exists; env vars still work.
try:
    _secrets = dict(st.secrets)
except Exception:
    _secrets = {}
for _k in ("ANTHROPIC_API_KEY", "APP_PASSWORD", "ACO_MODEL"):
    if _k in _secrets and not os.environ.get(_k):
        os.environ[_k] = _secrets[_k]

st.set_page_config(page_title="ACO Benchmark", page_icon="📊", layout="wide")

st.markdown("""
<style>
  .big-num{font-size:2.1rem;font-weight:800;line-height:1.05}
  .lbl{font-size:.74rem;color:#64748b;text-transform:uppercase;letter-spacing:.05em;font-weight:600}
  .pill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:.74rem;font-weight:700}
  .p-good{background:#d1fae5;color:#065f46}
  .p-mid{background:#fef3c7;color:#92400e}
  .p-bad{background:#fee2e2;color:#991b1b}
  .p-neut{background:#e5e7eb;color:#374151}
  .muted{color:#64748b;font-size:.83rem}
  .src{color:#94a3b8;font-size:.76rem;border-top:1px solid #e2e8f0;padding-top:10px;margin-top:22px}
  .warnbox{background:#fffbeb;border:1px solid #fcd34d;border-radius:8px;padding:10px 14px;font-size:.86rem;color:#92400e}
  .okbox{background:#ecfdf5;border:1px solid #6ee7b7;border-radius:8px;padding:10px 14px;font-size:.86rem;color:#065f46}
  [data-testid="stTooltipContent"]{max-height:75vh}
  table.bm{width:100%;max-width:780px;border-collapse:separate;border-spacing:0 3px;font-size:.9rem;border:none}
  table.bm th,table.bm td{border:none;padding:7px 12px}
  table.bm th{font-size:.78rem;font-weight:600;color:#64748b;text-align:right;vertical-align:bottom}
  table.bm th:first-child,table.bm td:first-child{text-align:left}
  table.bm td.val{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
  table.bm td.pct{width:270px;cursor:help}
  table.bm.compact td.pct{width:210px}
  table.bm .tag{font-size:.68rem;font-weight:600;border:1px solid #94a3b8;border-radius:4px;
    padding:0 4px;margin-left:6px;color:#64748b}
  table.bm th.txt,table.bm td.txt{text-align:left}
  table.bm td.ind{padding-left:34px}
  table.bm.det{max-width:720px} table.bm.det td.val{width:150px}
  table.bm.cms{max-width:1100px} table.bm.cms td.txt{white-space:nowrap;color:#64748b;font-size:.82rem}
  .takeaway{border-left:4px solid #64748b;background:rgba(128,128,128,.08);border-radius:6px;
    padding:10px 14px;margin:2px 0 16px;line-height:1.5}
  .takeaway.t-good{border-color:#16a34a} .takeaway.t-mid{border-color:#d97706}
  .takeaway.t-bad{border-color:#dc2626}
  .legend span{display:inline-block;width:11px;height:11px;border-radius:50%;margin:0 4px -1px 10px}
  .kpis{display:flex;flex-wrap:wrap;gap:10px;margin:6px 0 18px}
  .kpi{flex:1 1 135px;min-width:0;border:1px solid rgba(128,128,128,.3);border-radius:10px;padding:12px 14px;
    background:rgba(128,128,128,.05);cursor:help}
  .kpi .k-lbl{font-size:.78rem;font-weight:600;color:#64748b;line-height:1.35;min-height:2.7em}
  .kpi .k-val{font-size:1.45rem;font-weight:800;line-height:1.2;margin:2px 0 4px}
  .kpi .k-track{margin:12px 6px}
  .kpi .k-sub{font-size:.72rem;color:#64748b;margin-top:6px}
  .kpi.flag-yes{background:rgba(22,163,74,.13);border-color:rgba(22,163,74,.6)}
  .kpi.flag-no{background:rgba(220,38,38,.13);border-color:rgba(220,38,38,.6)}
  .kpi.flag-na{background:rgba(100,116,139,.13);border-color:rgba(100,116,139,.55)}
  .kpi.flag-yes .k-val{color:#16a34a} .kpi.flag-no .k-val{color:#dc2626}
  .kpi.flag-na .k-val{color:#64748b}
  .k-track{position:relative;height:4px;border-radius:2px;background:rgba(128,128,128,.35)}
  .k-mid{position:absolute;left:50%;top:-4px;width:2px;height:12px;background:rgba(128,128,128,.7)}
  .k-dot{position:absolute;top:50%;width:14px;height:14px;border-radius:50%;
    transform:translate(-50%,-50%);box-shadow:0 0 0 2px rgba(255,255,255,.85)}
  .k-word{display:inline-block;padding:1px 8px;border-radius:999px;color:#fff;
    font-size:.78rem;font-weight:700;white-space:nowrap}
  .rate{display:flex;align-items:center;gap:12px}
  .rate .k-track{flex:0 0 120px;margin:0 7px}
  table.bm.compact .rate .k-track{flex-basis:80px}
  .k-dot.t-good,.k-word.t-good{background:#15803d} .k-dot.t-mid,.k-word.t-mid{background:#d97706}
  .k-dot.t-bad,.k-word.t-bad{background:#dc2626} .k-dot.t-neut,.k-word.t-neut{background:#64748b}
  .mywrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
  table.bm.my{max-width:1100px;min-width:640px}
  table.bm.my td.yr{text-align:right;cursor:help;white-space:nowrap}
  table.bm.my .yr-v{font-weight:700;font-variant-numeric:tabular-nums;margin-bottom:3px}
  table.bm.my .yr-tag{font-size:.7rem;color:#64748b;margin-top:3px}
  table.bm.my td.chg{text-align:right;white-space:nowrap}
  table.bm.my .chg-raw{font-size:.75rem;color:#64748b;margin-top:3px}
  table.bm.my .chg-n{font-size:.78rem;color:#64748b}
  table.bm.my tr.sec td{font-size:.74rem;font-weight:700;text-transform:uppercase;
    letter-spacing:.05em;color:#64748b;padding-top:14px}
  .my-key{font-size:.8rem;color:#64748b;margin:4px 0 6px}
  .swipe{display:none;font-size:.76rem;color:#64748b;margin:0 0 4px}
  .step{font-size:.8rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;
    color:#64748b;margin:16px 0 6px}
  .st-key-view_aco button,.st-key-view_org button{min-height:74px;border-radius:12px;
    border-width:2px;justify-content:flex-start;text-align:left;padding:12px 18px}
  .st-key-view_aco button p,.st-key-view_org button p{font-size:1.02rem;line-height:1.4}
  .st-key-view_aco button *,.st-key-view_org button *{white-space:normal!important;
    overflow:visible!important;text-overflow:clip!important}
  .st-key-view_aco button[kind="primary"],.st-key-view_org button[kind="primary"]{
    background:rgba(47,134,232,.14);border-color:#2f86e8;color:inherit;
    box-shadow:0 0 0 3px rgba(47,134,232,.18)}
  .st-key-view_aco button[kind="secondary"],.st-key-view_org button[kind="secondary"]{
    background:transparent;border-color:rgba(128,128,128,.35);opacity:.8}
  table.bm.my.org{min-width:1280px;max-width:none} table.bm.my.org td:first-child{white-space:normal;min-width:200px}
  table.bm.my tr.tot td{border-bottom:2px solid rgba(128,128,128,.35)}
  .my-key i{display:inline-block;vertical-align:middle;margin:0 5px 0 12px}
  @media (max-width:640px){table.bm td.pct,table.bm.compact td.pct{width:auto}
    .rate .k-track{display:none} table.bm th,table.bm td{padding:6px 6px} .swipe{display:block}}
</style>
""", unsafe_allow_html=True)

if os.environ.get("APP_PASSWORD") and not st.session_state.get("_ok"):
    st.title("ACO Benchmark")
    with st.form("gate"):
        pw = st.text_input("Access passphrase", type="password")
        if st.form_submit_button("Enter"):
            if pw == os.environ["APP_PASSWORD"]:
                st.session_state["_ok"] = True
                st.rerun()
            else:
                st.error("Incorrect passphrase.")
    st.stop()


# ---------------------------------------------------------------- helpers
def load_prompt(name: str) -> str:
    """Load a prompt and splice in the shared MSSP context."""
    txt = (PROMPTS / name).read_text()
    shared = (PROMPTS / "_shared_context.md")
    return txt.replace("{shared_context}", shared.read_text() if shared.exists() else "")


def no_math(text: str) -> str:
    # Streamlit markdown renders text between two $ signs as LaTeX, which eats
    # the dollar signs of amounts like "$445 ... $362".
    return text.replace("$", "\\$")


def claude(prompt: str, max_tokens: int = 1100) -> str:
    """Narrative text from Claude, escaped for display with st.markdown."""
    import anthropic
    client = anthropic.Anthropic()
    msg = client.messages.create(
        model=os.environ.get("ACO_MODEL", "claude-sonnet-4-6"),
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return no_math("".join(b.text for b in msg.content if hasattr(b, "text")).strip())


def fmt(v, unit):
    if v is None:
        return "—"
    if unit in ("$", "$pmpy"): return f"{'-' if v < 0 else ''}${abs(v):,.0f}"
    if unit == "%":     return f"{v:.2f}%"
    if unit == "lives": return f"{v:,.0f}"
    if unit == "days":  return f"{v:.1f}"
    if unit == "ratio": return f"{v:.4f}"
    if unit == "pct_ratio": return f"{v * 100:.2f}%"
    if unit == "score": return f"{v:.3f}"
    if unit == "per 1k":return f"{v:,.0f}"
    if unit == "measure": return f"{v:.2f}"
    return f"{v}"


# Cutoffs apply to the percentile as displayed (rounded), so "p90" always reads Excellent.
def perf_tier(p) -> str:
    """good (p60+) / mid (p40–59) / bad (below p40) by direction-adjusted percentile."""
    if p is None:
        return "neut"
    p = round(p)
    return "good" if p >= 60 else ("bad" if p < 40 else "mid")


def perf_word(p: float) -> str:
    """Plain-language rating on the same cutoffs as perf_tier's colors."""
    p = round(p)
    words = ("Poor", "Below Average", "Average", "Above Average", "Excellent")
    return words[0 if p < 10 else 1 if p < 40 else 2 if p < 60 else 3 if p < 90 else 4]


def beats(p: float) -> str:
    """Short, plain form of a direction-adjusted percentile for pills and chart labels."""
    return f"beats {round(p)}%"


def better(p: float, who: str = "peers") -> str:
    """Sentence form: 'better than 68% of peers'."""
    return f"better than {round(p)}% of {who}"


def fmt_money_short(v) -> str:
    if v is None:
        return "—"
    sign, a = ("-" if v < 0 else ""), abs(v)
    if a >= 1e6:
        return f"{sign}${a / 1e6:.1f}M"
    if a >= 1e3:
        return f"{sign}${a / 1e3:.0f}K"
    return f"{sign}${a:,.0f}"


def perf_pill(c: dict) -> str:
    p = c.get("performance_pct")
    if p is None:
        return '<span class="pill p-neut">no data</span>'
    return f'<span class="pill p-{perf_tier(p)}">{perf_word(p)} · {beats(p)}</span>'


COHORT_LABELS = {"track": "Track", "risk_model": "Risk model", "rev_cat": "Revenue category",
                 "size_band": "Size band", "all": "All ACOs", "regional": "Regional"}
COHORT_CHOICES = ["track", "regional", "rev_cat", "size_band", "all"]

COHORT_HELP = f"""\
Choose which group of ACOs this one is ranked against. Percentiles and medians \
change with the group you pick.

- **Track**: ACOs in the same MSSP track (BASIC A–E or ENHANCED). Tracks set how much \
downside risk an ACO carries and how much of its savings it can keep, so this is the \
closest like-for-like comparison on financial terms.
- **Regional**: ACOs that serve at least one of the same states. This is the best proxy \
for competing in the same local market. ACOs that span several states get large, broad \
peer groups. Service areas come from that year's CMS ACO Participants file.
- **Revenue category**: high-revenue vs. low-revenue ACOs as CMS classifies them. \
High-revenue ACOs usually include a hospital or health system; low-revenue ACOs are \
usually physician-led.
- **Size band**: ACOs with a similar number of assigned beneficiaries (<5K, 5–10K, \
10–25K, 25–50K, 50–100K, 100K+). Smaller ACOs' results tend to swing more from year \
to year.
- **All ACOs**: every ACO in the performance year, for the broadest national view.

Once an ACO is selected, each option shows its group, how many ACOs are in it, and how \
many of those share this ACO's BY3 vintage (the year its benchmark was set). Counts \
under {engine.MIN_REGIONAL_N} are marked ⚠️ and should be read as directional."""

VINTAGE_HELP = """\
**Off:** every metric is ranked against all ACOs in the selected group.

**On:** every metric, on every tab, is ranked only against ACOs in the selected group whose \
benchmark year 3 (BY3) is the same as this ACO's.

Expense trend and risk score ratio always use same-vintage ACOs either way, because \
those two ratios depend on when the benchmark was set."""

BY3_NOTE = ("Expense trend and risk score ratio are always compared only against ACOs in "
            "the group that share this ACO's BY3 vintage, since those ratios depend on when "
            "the benchmark was set.")


def sticky(key: str, options: list, default=None) -> dict:
    """Widget kwargs that re-apply its last valid choice every run."""
    # Option labels that embed live counts otherwise come back blank or stale once the
    # labels change, e.g. after picking a different ACO or year.
    keep = f"_{key}"
    if default is not None:
        st.session_state.setdefault(keep, default)
    if st.session_state.get(keep) in options:
        st.session_state[key] = st.session_state[keep]

    def remember():
        if st.session_state[key] in options:
            st.session_state[keep] = st.session_state[key]
    return {"key": key, "on_change": remember}


def cohort_radio(aco_id: str | None, py: int) -> tuple[str, bool]:
    """The 'Compare against' selector plus the same-vintage switch."""
    sizes = engine.cohort_sizes(aco_id, py) if aco_id else {}

    def count(n: int) -> str:
        return f"{'⚠️ ' if n < engine.MIN_REGIONAL_N else ''}{n}"

    def label(c: str) -> str:
        base = COHORT_LABELS.get(c, c)
        if c not in sizes:
            return base
        value, n, n_vint = sizes[c]
        group = "" if value == base else f": {value}"
        return f"{base}{group} · {count(n)} ACOs ({count(n_vint)} same vintage)"

    cohort = st.radio("Compare against", COHORT_CHOICES, format_func=label, horizontal=True,
                      help=f"{COHORT_HELP}\n\n{BY3_NOTE}",
                      **sticky("cohort", COHORT_CHOICES, default=COHORT_CHOICES[0]))
    row = engine.get_aco(aco_id, py) if aco_id else None
    vintage = f" ({row['by3_vintage']})" if row and row.get("by3_vintage") else ""
    vintage_only = st.toggle(f"Same BY3 vintage only{vintage}", key="vintage",
                             help=VINTAGE_HELP)
    return cohort, vintage_only


ORG_COHORT_LABELS = {"track": "Each member's track", "regional": "Each member's region",
                     "rev_cat": "Each member's revenue category",
                     "size_band": "Each member's size band", "all": "All ACOs"}
ORG_COHORT_HELP = """\
Organizations are rated through their member ACOs. Each member is ranked against ACOs in \
its own group for the choice here, then the organization's percentile is the average of \
those member percentiles, weighted by assigned beneficiaries.

- **Each member's track**: an ENHANCED member against ENHANCED ACOs, a BASIC-E member \
against BASIC-E ACOs, and so on.
- **Each member's region**: against ACOs serving at least one of the same states.
- **Each member's revenue category / size band**: against high- or low-revenue ACOs, or \
ACOs of similar size.
- **All ACOs**: every member against every ACO that year.

Risk score ratio and expense trend always compare each member only with ACOs that share \
its BY3 year."""


def org_cohort_radio() -> tuple[str, bool]:
    """'Compare against' for the organization view: it sets each member ACO's peer group."""
    cohort = st.radio("Compare each member against", COHORT_CHOICES,
                      format_func=ORG_COHORT_LABELS.get, horizontal=True, help=ORG_COHORT_HELP,
                      **sticky("cohort", COHORT_CHOICES, default=COHORT_CHOICES[0]))
    vintage_only = st.toggle("Same BY3 vintage only", key="vintage",
                             help="Rank every member only against ACOs that share its BY3 year, "
                                  "for every metric.")
    return cohort, vintage_only


def cohort_text(c: dict) -> str:
    """'Track: ENHANCED', plus the vintage when the group was narrowed to it."""
    text = f'{COHORT_LABELS.get(c["name"], c["name"])}: {c["value"]}'
    return f"{text}, same BY3 vintage only" if c.get("same_vintage") else text


def flags_by_key(flags: list[dict]) -> dict:
    return {f["key"]: f for f in (flags or [])}


def rank_tip(r: dict, unit, group: str) -> str:
    """Hover text: comparison group, median and middle 50%, as an escaped title attribute."""
    tip = [f'{group}{", same BY3 vintage" if r.get("same_vintage") else ""} (n={r["cohort_n"]})',
           f'Median: {fmt(r.get("cohort_p50"), unit)}',
           f'Middle 50%: {fmt(r.get("cohort_p25"), unit)} – {fmt(r.get("cohort_p75"), unit)}']
    if unit == "$pmpy" and r.get("value") is not None:
        tip.append(f'PMPM: {pmpm(r["value"])} (median {pmpm(r.get("cohort_p50"))})')
    if r["cohort_n"] < engine.MIN_REGIONAL_N:
        tip.append(f"Fewer than {engine.MIN_REGIONAL_N} ACOs: directional only")
    return "&#10;".join(html.escape(t) for t in tip)


def pmpm(v) -> str:
    """A PMPY dollar amount as per member per month."""
    return "—" if v is None else f"{'-' if v < 0 else ''}${abs(v) / 12:,.2f}"


def rating(p: float, small: bool = False) -> tuple[str, str]:
    """(percentile track with a dot, rating pill like 'Above Average · p82')."""
    tier = perf_tier(p)
    track = (f'<div class="k-track"><span class="k-mid"></span><span class="k-dot t-{tier}" '
             f'style="left:{min(max(p, 0), 100):.0f}%"></span></div>')
    word = (f'<span class="k-word t-{tier}">{perf_word(p)} · {beats(p)}'
            f'{" !" if small else ""}</span>')
    return track, word


def pct_cell(r: dict | None, unit, group: str, note: str | None = None) -> str:
    """Percentile track and rating; hovering shows the comparison group's median and middle 50%."""
    if note or not r or r.get("performance_pct") is None:
        return (f'<td class="pct" title="{html.escape(note or "No comparison available")}">'
                f'<span class="k-word t-neut">No data</span></td>')
    track, word = rating(r["performance_pct"], r["cohort_n"] < engine.MIN_REGIONAL_N)
    return (f'<td class="pct" title="{rank_tip(r, unit, group)}">'
            f'<div class="rate">{track}{word}</div></td>')


def name_cell(label: str, tags=(), title: str = "") -> str:
    tag_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in tags)
    return f'<td title="{html.escape(title)}">{html.escape(label)}{tag_html}</td>'


def rank_table(title: str, subtitle: str, rows: list[str], first_col: str = "Metric",
               value_col: str = "Value", compact: bool = False) -> str:
    """Name | value | one colored percentile column for the selected comparison group."""
    head = (f'<tr><th>{first_col}</th><th>{value_col}</th><th style="text-align:center">'
            f'{html.escape(title)}<br><span style="font-weight:400">{html.escape(subtitle)}</span>'
            f'</th></tr>')
    cls = "bm compact" if compact else "bm"
    # &#36; keeps dollar values out of Streamlit's $...$ math rendering, attributes included.
    return (f'<table class="{cls}"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>'
            .replace("$", "&#36;"))


def table_row(name_td: str, value: str, pct_td: str) -> str:
    return f'<tr>{name_td}<td class="val">{value}</td>{pct_td}</tr>'


def cohort_header(c: dict) -> tuple[str, str]:
    """Column title and subtitle for a quality or expense profile's cohort."""
    vint = ", same BY3 vintage" if c.get("same_vintage") else ""
    return COHORT_LABELS.get(c["name"], c["name"]), f'{c["value"]} · {c["n_peers"]} ACOs{vint}'


TABLE_LEGEND = (
    '<div class="muted legend">The dot shows where this ACO sits in the group; the tick is the '
    'median. "Beats 68%" means it did better than 68% of the comparison group on that metric '
    '(lower cost counts as better), so a higher number is always better.'
    '<span style="background:#dc2626"></span>Poor (beats under 10%) / Below Average (beats 10–39%)'
    '<span style="background:#d97706"></span>Average (beats 40–59%)'
    '<span style="background:#15803d"></span>Above Average (beats 60–89%) / Excellent (beats 90%+).'
    ' Hover a metric name for how its direction is judged, and a row for the group median and middle 50%; ! marks a group under '
    f'{engine.MIN_REGIONAL_N} ACOs.</div>')


def benchmark_table(rep: dict, keys: list[str], focus: str, sizes: dict,
                    qps_state: str | None = None) -> str:
    """One row per metric, one colored percentile column for the selected cohort."""
    metrics = [(k, rep["metrics"][k]) for k in keys if k in rep["metrics"]]
    pick = focus if any(focus in m["comparisons"] for _, m in metrics) else "all"
    value, n, n_vint = sizes.get(pick, ("All ACOs", None, None))
    base = COHORT_LABELS.get(pick, pick)
    count = (f"{n_vint} ACOs, same BY3 vintage" if rep.get("vintage_only") else f"{n} ACOs")
    rows = []
    for key, m in metrics:
        tags = ["BY3"] if m.get("vintage_sensitive") else []
        if key == "quality_score" and qps_state:
            tags.append(f"QPS met: {qps_state}")
        c = m["comparisons"].get(pick)
        group = f'{base}: {c["cohort_value"]}' if c else base
        rows.append(table_row(name_cell(m["label"], tags, m["description"]),
                              fmt(m["value"], m["unit"]),
                              pct_cell(c, m["unit"], group,
                                       m.get("unavailable"))))
    return rank_table(base, ("" if value == base else f"{value} · ") + count, rows)


def kpi_box(label: str, value: str, r: dict | None, unit, group: str,
            sub: str = "", extra_tip: list[str] = ()) -> str:
    p = r.get("performance_pct") if r else None
    if p is None:
        rating_html, tip = '<div class="k-sub">No comparison available</div>', ""
    else:
        rating_html = "".join(rating(p, r["cohort_n"] < engine.MIN_REGIONAL_N))
        tip = rank_tip(r, unit, group)
    if extra_tip:
        tip = "&#10;".join([tip] * bool(tip) + [html.escape(t) for t in extra_tip])
    sub_html = f'<div class="k-sub">{html.escape(sub)}</div>' if sub else ""
    return (f'<div class="kpi" title="{tip}"><div class="k-lbl">{html.escape(label)}</div>'
            f'<div class="k-val">{value}</div>{rating_html}{sub_html}</div>')


def group_label(pick: str, value: str) -> str:
    """'Track: ENHANCED', or the value alone when it already names the group ('Regional peers (CA)')."""
    base = COHORT_LABELS.get(pick, pick)
    return value if value.lower().startswith(base.lower()) else f"{base}: {value}"


def metric_box(rep: dict, key: str, label: str, pick: str, lead: str = "",
               extra_tip: list[str] = ()) -> str:
    m = rep["metrics"][key]
    c = m["comparisons"].get(pick)
    group = group_label(pick, c["cohort_value"]) if c else COHORT_LABELS.get(pick, pick)
    vint = ", same BY3 vintage" if c and c.get("same_vintage") else ""
    sub = f'vs {group}{vint} · {c["cohort_n"]} ACOs' if c else ""
    sub = " · ".join(x for x in (lead, sub) if x)
    return kpi_box(label, fmt(m["value"], m["unit"]), c, m["unit"], group, sub, extra_tip)


def adjustment_key(rep: dict) -> str:
    """The applied benchmark adjustment, or the regional one where CMS didn't say (PY2023)."""
    return "final_adj" if rep["metrics"]["final_adj"]["value"] is not None else "reg_adj"


def adjustment_box(rep: dict, pick: str) -> str:
    """Benchmark adjustment CMS applied (largest of regional / prior savings / population)."""
    key = adjustment_key(rep)
    if key == "reg_adj":
        return metric_box(rep, key, "Regional Adjustment ($ PMPY)", pick,
                          "Applied adjustment not published this year",
                          ["CMS did not publish which adjustment it applied this year."])
    kind = rep["aco"].get("final_adj_type") or ""
    parts = []
    for k, short in (("reg_adj", "Regional"), ("prior_sav_adj", "Prior savings"),
                     ("pop_adj", "Population")):
        v = rep["metrics"][k]["value"]
        if v is not None:
            parts.append(f"{short}: {fmt(v, '$')}")
    tip = (["CMS applies the largest of the regional, prior savings and population "
            "adjustments (agreements from 2024; earlier ones always get the regional one)."]
           + (["This ACO — " + ", ".join(parts)] if parts else []))
    lead = "No adjustment applied" if kind.startswith("No") else f"{kind} applied"
    return metric_box(rep, key, "Benchmark Adjustment ($ PMPY)", pick, lead, tip)


def pc_flex_text(flex: dict | None) -> str:
    """'$167,498' when the ACO got a PC Flex settlement adjustment, otherwise 'N/A'."""
    if flex and flex.get("adjustment"):
        return fmt(flex["adjustment"], "$")
    if flex and flex.get("participant"):
        return "N/A (PC Flex participant, no adjustment)"
    return "N/A"


# (flag key, box label, plain-language note for Yes / No / N/A)
QUALITY_GATES = [
    ("Met_SSP_quality_reporting_requirements", "Met Quality Reporting Requirements",
     {"Yes": "Reported the quality data the program requires",
      "No": "Incomplete reporting: cannot meet the quality standard",
      "N/A": "Not published in this year's CMS file"}),
    ("Met_QPS", "Met Quality Performance Standard",
     {"Yes": "Qualifies for its track's full sharing rate",
      "No": "Missed: sharing rate is scaled down or forfeited",
      "N/A": "Not published in this year's CMS file"}),
    ("Met_AltQPS", "Met Alternative Quality Standard",
     {"Yes": "Missed the main standard but met this backup: savings shared at a scaled rate",
      "No": "Missed both standards: not eligible to share savings",
      "N/A": "Not needed: the main standard was met"}),
]


def flag_box(label: str, flag: dict | None, notes: dict) -> str:
    """Yes / No / N/A box tinted green, red or gray; hover shows the flag's definition."""
    state = flag["state"] if flag and flag["state"] in ("Yes", "No") else "N/A"
    tip = html.escape(flag["description"]) if flag else ""
    return (f'<div class="kpi flag-{state.replace("/", "").lower()}" title="{tip}">'
            f'<div class="k-lbl">{html.escape(label)}</div><div class="k-val">{state}</div>'
            f'<div class="k-sub">{html.escape(notes[state])}</div></div>')


def quality_boxes(rep: dict, pick: str, flags: dict) -> str:
    boxes = [metric_box(rep, "quality_score", "Composite Quality Score", pick)]
    # Under the EUC (disaster) policy an ACO that couldn't report is assigned the 40th-percentile
    # score and still meets the standard, so "No" on reporting isn't disqualifying for it.
    euc = flags.get("Recvd40p", {}).get("state") == "Yes"
    for key, label, notes in QUALITY_GATES:
        if euc and key == "Met_SSP_quality_reporting_requirements":
            notes = {**notes, "No": "Not reported, but excused under CMS's disaster (EUC) policy"}
        boxes.append(flag_box(label, flags.get(key), notes))
    return f'<div class="kpis">{"".join(boxes)}</div>'.replace("$", "&#36;")


def threshold(py: int) -> str:
    """The MIPS percentile behind the quality standard: 30th in PY2023, 40th from PY2024."""
    return "30th" if py <= 2023 else "40th"


def quality_takeaway(name: str, py: int, flags: dict, score: dict, group: str,
                     domains: list[dict]) -> str:
    """Two-sentence verdict on the quality gates and where the ACO ranks, from the CMS flags."""
    name = html.escape(name)
    th = threshold(py)
    state = {k: f.get("state") for k, f in flags.items()}
    euc = state.get("Recvd40p") == "Yes"
    if state.get("Met_QPS") == "Yes":
        tone = "good"
        if euc:
            how = f" with its score set at the {th}-percentile floor under CMS's disaster (EUC) policy"
        elif state.get("Met_40pctl") == "Yes":
            how = f" by scoring at or above the {th}-percentile MIPS quality threshold"
        elif state.get("Met_Incentive") == "Yes":
            how = (" through the eCQM / MIPS CQM reporting incentive, despite scoring below the "
                   f"{th}-percentile threshold")
        elif state.get("Met_FirstYear") == "Yes":
            how = f" under the first-year ACO policy, despite scoring below the {th}-percentile threshold"
        else:
            how = ""
        first = (f"<b>{name} met CMS's quality performance standard for PY{py}</b>{how}, so it can "
                 f"share savings at its track's full rate.")
    elif state.get("Met_AltQPS") == "Yes":
        tone = "mid"
        first = (f"<b>{name} missed CMS's quality performance standard for PY{py} but met the "
                 f"alternative standard</b>, so it shares savings at a reduced rate scaled to its "
                 f"quality score.")
    elif state.get("Met_QPS") == "No":
        tone = "bad"
        first = (f"<b>{name} missed both CMS's quality performance standard and the alternative "
                 f"standard for PY{py}</b>, so it is not eligible to share in savings.")
    else:
        tone = "neut"
        first = f"CMS did not publish whether {name} met the quality performance standard for PY{py}."

    where = ""
    if len(domains) >= 2:
        weak, strong = domains[0], domains[-1]
        where = (f"weakest in {weak['domain'].lower()} ({better(weak['avg_performance_pct'])} "
                 f"on average) and strongest in {strong['domain'].lower()} "
                 f"({better(strong['avg_performance_pct'])})")
    p = score.get("performance_pct") if score else None
    if euc and where:
        second = (f"Because that score is a floor, its own measure results say more: against "
                  f"{group} they are {where}.")
    elif euc:
        second = "That score is a floor rather than a measured result, and no measure results were reported."
    elif p is not None:
        second = (f"Its composite score of {fmt(score['value'], '%')} is "
                  f"{perf_word(p).lower()} against {group} ({better(p, 'them')})"
                  f"{'; it is ' + where if where else ''}.")
    else:
        second = ""
    return f'<div class="takeaway t-{tone}">{first} {second}</div>'


def _rank_phrase(c: dict | None, pick: str) -> str:
    """'above average against Regional peers (CA) (better than 71% of them)', or ''."""
    if not c or c.get("performance_pct") is None:
        return ""
    p = c["performance_pct"]
    return (f"{perf_word(p).lower()} against {group_label(pick, c['cohort_value'])} "
            f"({better(p, 'them')})")


def performance_takeaway(rep: dict, pick: str, savings: dict | None, flags: dict, name: str,
                         py: int) -> str:
    """Two-sentence read of the headline boxes: the savings result, then the best and worst KPI."""
    name = html.escape(name)
    sr = rep["metrics"]["savings_rate"]
    rate = f"{fmt(sr['value'], '%')} savings rate"
    ranked = _rank_phrase(sr["comparisons"].get(pick), pick)
    on_rate = f" on a {rate}" + (f", {ranked}" if ranked else "")
    total = savings["total"] if savings else None
    if total and total > 0:
        tone, first = "good", f"<b>{name} earned {fmt_money_short(total)} in shared savings for PY{py}</b>{on_rate}."
    elif total and total < 0:
        tone, first = "bad", f"<b>{name} owed {fmt_money_short(-total)} in shared losses for PY{py}</b>{on_rate}."
    else:
        tone, first = "mid", f"<b>{name} earned no shared savings payment for PY{py}</b>{on_rate}."

    others = []
    for key, short in (("quality_score", "quality score"), ("expense_trend_by3_py", "medical expense trend"),
                       ("risk_ratio_by3_py", "risk score ratio"),
                       (adjustment_key(rep), "benchmark adjustment" if adjustment_key(rep) == "final_adj"
                        else "regional adjustment")):
        c = rep["metrics"][key]["comparisons"].get(pick)
        if c and c.get("performance_pct") is not None:
            others.append((c["performance_pct"], short))
    second = ""
    if len(others) >= 2:
        (lo, lo_name), (hi, hi_name) = min(others), max(others)
        second = (f"Out of the key performance metrics, the strongest is {hi_name} "
                  f"({perf_word(hi).lower()}, {better(hi)}) and the weakest is {lo_name} "
                  f"({perf_word(lo).lower()}, {better(lo)}).")
    flex = rep["aco"].get("pc_flex") or {}
    if flex.get("adjustment"):
        after = flex.get("total_after")
        result = ("" if after is None else
                  f", bringing its final payment to {fmt_money_short(after)}" if after > 0 else
                  f", reducing what it owes to {fmt_money_short(-after)}" if after < 0 else "")
        first += (f" As an ACO PC Flex Model participant it also receives a "
                  f"{fmt_money_short(flex['adjustment'])} settlement adjustment{result}.")
    if flags.get("Met_QPS", {}).get("state") == "No":
        second += " It missed CMS's quality performance standard, which reduces its sharing rate."
    return f'<div class="takeaway t-{tone}">{first} {second}</div>'.replace("$", "&#36;")


def expense_boxes(rep: dict, pick: str) -> str:
    boxes = [metric_box(rep, "per_capita_exp", "Total Per-Capita Expenditure ($ PMPY)", pick),
             metric_box(rep, "expense_trend_by3_py", "Medical Expense Trend (BY3 → PY)", pick),
             metric_box(rep, "risk_ratio_by3_py", "Risk Score Ratio (BY3 → PY)", pick)]
    return f'<div class="kpis">{"".join(boxes)}</div>'.replace("$", "&#36;")


def expense_takeaway(rep: dict, pick: str, ep: dict, name: str, py: int) -> str:
    """Cost growth against risk growth since BY3, then the biggest gaps and strongest areas."""
    name = html.escape(name)
    tr_m, rr_m = rep["metrics"]["expense_trend_by3_py"], rep["metrics"]["risk_ratio_by3_py"]
    tr, rr, by3 = tr_m["value"], rr_m["value"], rep["aco"].get("by3_year")

    def change(ratio: float) -> str:
        return f"{'grew' if ratio >= 1 else 'fell'} {abs(ratio - 1) * 100:.1f}%"

    c = tr_m["comparisons"].get(pick)
    tone = perf_tier(c.get("performance_pct")) if c else "neut"
    if tr is not None and rr is not None:
        verdict = ("cost is rising faster than documented acuity explains" if tr > rr
                   else "cost growth is matched by documented acuity")
        first = (f"<b>{name}'s per-capita cost {change(tr)} from BY3 {int(by3)} to PY{py} while "
                 f"documented risk {change(rr)}</b>, so {verdict}.")
        ranked = _rank_phrase(c, pick)
        if ranked:
            first += f" Its expense trend is {ranked}, same BY3 vintage."
    else:
        first = f"<b>CMS did not publish {name}'s BY3 → PY expense trend for PY{py}.</b>"

    def items(ms: list[dict]) -> str:
        return " and ".join(f"{m['label']} ({fmt(m['value'], m['unit'])} vs a "
                            f"{fmt(m['cohort_p50'], m['unit'])} median, {better(m['performance_pct'])})"
                            for m in ms)
    gaps = [m for m in ep["biggest_gaps"] if m["performance_pct"] < 40][:2]
    strong = [m for m in ep["top_strengths"] if m["performance_pct"] >= 60][:2]
    parts = []
    if gaps:
        parts.append(f"its biggest gaps are {items(gaps)}")
    if strong:
        parts.append(f"its strongest areas are {items(strong)}")
    second = ("Against " + cohort_text(ep["cohort"]) + ", " + "; ".join(parts) + ".") if parts else ""
    return f'<div class="takeaway t-{tone}">{first} {second}</div>'.replace("$", "&#36;")


# (label, flag key, indented under the row above, bold, a pass/fail gate rather than a fact)
QUALITY_DETERMINATION = [
    ("Met Shared Savings Program quality reporting requirements",
     "Met_SSP_quality_reporting_requirements", False, False, True),
    ("Reported via CMS Web Interface", "Report_WI", True, False, False),
    ("Reported via eCQM / MIPS CQM / Medicare CQM", "Report_eCQM_CQM_MedicareCQM", True, False, False),
    ("Reported via eCQM", "Report_eCQM", True, False, False),
    ("Reported via MIPS CQM †", "Report_CQM", True, False, False),
    ("Reported via Medicare CQM", "Report_MedicareCQM", True, False, False),
    ("Affected by extreme and uncontrollable circumstances (score set to at least the 40th "
     "percentile)", "Recvd40p", False, False, False),
    ("ACO met the Quality Performance Standard", "Met_QPS", False, True, True),
    ("Pathway: quality score at or above the 40th-percentile MIPS score", "Met_40pctl", True, False, True),
    ("Pathway: met the eCQM / MIPS CQM reporting incentive", "Met_Incentive", True, False, True),
    ("Pathway: first-year ACO that met the reporting requirements", "Met_FirstYear", True, False, True),
    ("ACO met the Alternative Quality Performance Standard", "Met_AltQPS", False, True, True),
]


def published(flag: dict | None) -> bool:
    """False for a reporting-method flag CMS didn't publish this year (they changed in PY2025)."""
    return not (flag and flag["key"].startswith("Report_") and flag["state"] == "n/a")


def yes_no(state, gate: bool = True) -> str:
    """Yes/No pill: green/red for pass/fail gates, gray for plain facts and N/A."""
    shown = state if state in ("Yes", "No") else "N/A"
    tier = {"Yes": "good", "No": "bad"}.get(shown, "neut") if gate else "neut"
    return f'<span class="k-word t-{tier}">{shown}</span>'


def determination_table(score_text: str, flags: dict, py: int) -> str:
    """CMS Tables 1–2 layout: the quality score and each Yes/No gate behind the standard."""
    rows = [f'<tr><td>Quality score</td><td class="val">{score_text}</td></tr>']
    # One pathway is enough, so a pathway's "No" only counts against an ACO that missed the standard.
    met_qps = flags.get("Met_QPS", {}).get("state") == "Yes"
    for label, key, indent, bold, gate in QUALITY_DETERMINATION:
        f = flags.get(key)
        if not published(f):
            continue
        if met_qps and label.startswith("Pathway:"):
            gate = f is not None and f["state"] == "Yes"
        label = label.replace("40th", threshold(py))
        text = f"<b>{html.escape(label)}</b>" if bold else html.escape(label)
        rows.append(f'<tr><td class="{"ind" if indent else ""}" '
                    f'title="{html.escape(f["description"]) if f else ""}">{text}</td>'
                    f'<td class="val">{yes_no(f["state"] if f else None, gate)}</td></tr>')
    rows.append('<tr><td>Population and income adjustment bonus points</td>'
                '<td class="val muted">Not in the public CMS file</td></tr>')
    return (f'<table class="bm det"><thead><tr><th class="txt">Quality determination</th>'
            f'<th>Result</th></tr></thead><tbody>{"".join(rows)}</tbody></table>')


def measure_group(m: dict, group: str) -> str:
    """Multi-method measures (001, 134, 236) are compared only within the ACO's reporting method."""
    return f"{group}, {m['collection']} reporters only" if m.get("same_method") else group


def measure_table(items: list[dict], title: str, subtitle: str, group: str,
                  with_collection: bool) -> str:
    """CMS Table 3 / Table 5 layout: measure #, title, rate, SSP ACO mean, plus our rating."""
    def order(m):
        mid = m["measure_id"]
        return (1, int(mid[6:])) if mid.startswith("CAHPS-") else (0, int(mid))

    head = ('<tr><th class="txt">#</th><th class="txt">Measure</th>'
            + ('<th class="txt">Reported via</th>' if with_collection else '')
            + '<th>Rate</th><th>SSP ACO mean</th><th style="text-align:center">'
            + f'{html.escape(title)}<br><span style="font-weight:400">{html.escape(subtitle)}</span>'
            + '</th></tr>')
    rows = []
    for m in sorted(items, key=order):
        tags = (["Outcome"] if m["outcome"] else []) + (
            ["lower is better"] if m["higher_is_better"] is False else [])
        label = m["label"].removeprefix("CAHPS: ")
        rows.append(f'<tr><td>{m["measure_id"]}</td>{name_cell(label, tags, m["description"])}'
                    + (f'<td class="txt">{m["collection"]}</td>' if with_collection else '')
                    + f'<td class="val">{fmt(m["value"], "measure")}</td>'
                    + f'<td class="val">{fmt(m["aco_mean"], "measure")}</td>'
                    + pct_cell(m, "measure", measure_group(m, group)) + '</tr>')
    return (f'<table class="bm cms"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table>'
            .replace("$", "&#36;"))


def headline_boxes(rep: dict, pick: str, savings: dict | None) -> str:
    """The six headline KPIs vs the selected group; BY3 → PY ratios use same-vintage peers."""
    boxes = []
    for key, label in (("savings_rate", "Savings Rate"), ("shared_savings", "Shared Savings / Losses"),
                       ("quality_score", "Quality Score"),
                       ("expense_trend_by3_py", "Medical Expense Trend (BY3 → PY)"),
                       ("risk_ratio_by3_py", "Risk Score Ratio (BY3 → PY)"),
                       ("adjustment", "")):
        if key == "shared_savings":
            if not savings:
                continue
            total = savings["total"]
            group = group_label(pick, savings["cohort"]["value"])
            vint = ", same BY3 vintage" if savings.get("same_vintage") else ""
            sub = ("No shared savings earned" if not total else
                   f'{fmt(abs(savings["pmpy"]), "$")} PMPY'
                   f'{"" if total > 0 else " owed"} vs {group}{vint} · '
                   f'{savings["cohort_n"]} ACOs')
            flex = rep["aco"].get("pc_flex") or {}
            tip = pm_lines(savings)
            if flex.get("adjustment"):
                sub += f' · plus {fmt_money_short(flex["adjustment"])} PC Flex adjustment'
                tip += [f'PC Flex settlement adjustment: {fmt(flex["adjustment"], "$")}; '
                       f'final amount {fmt(flex["total_after"], "$")}. Ranked before the '
                       f'adjustment, like every other ACO.']
            boxes.append(kpi_box(label, fmt_money_short(total), savings, "$", group, sub, tip))
            continue
        if key == "adjustment":
            boxes.append(adjustment_box(rep, pick))
            continue
        boxes.append(metric_box(rep, key, label, pick))
    return f'<div class="kpis">{"".join(boxes)}</div>'.replace("$", "&#36;")


# ---------------------------------------------------------------- multi-year view
# (key, label, unit, higher_is_better, section) for the multi-year key metrics table.
MY_ROWS = [
    ("savings_rate", "Savings Rate", "%", True, "Financial"),
    ("shared_savings", "Shared Savings / Losses", "$", True, "Financial"),
    ("final_adj", "Benchmark Adjustment ($ PMPY)", "$pmpy", True, "Financial"),
    ("reg_adj", "Regional Adjustment ($ PMPY)", "$pmpy", True, "Financial"),
    ("per_capita_exp", "Per-Capita Expenditure ($ PMPY)", "$pmpy", False, "Financial"),
    ("n_beneficiaries", "Assigned Beneficiaries", "lives", True, "Financial"),
    ("risk_ratio_by3_py", "Risk Score Ratio (BY3 → PY)", "pct_ratio", True, "BY3"),
    ("expense_trend_by3_py", "Medical Expense Trend (BY3 → PY)", "pct_ratio", False, "BY3"),
    ("quality_score", "Quality Score", "%", True, "Quality"),
    ("met_qps", "Met Quality Performance Standard", None, None, "Quality"),
    ("readmits_proxy", "Readmissions (Measure 479)", "%", False, "Quality"),
    ("cahps_avg", "Patient Experience (CAHPS average)", "measure", True, "Quality"),
]
MY_DESC = {
    "shared_savings": "Earned shared savings (losses negative). Ranked per person-year (PMPY) so ACO "
                      "size doesn't drive the percentile.",
    "final_adj": "The benchmark adjustment CMS applied: the largest of regional, prior savings "
                 "and population for agreements from 2024. Not published for PY2023.",
    "met_qps": "Whether the ACO met CMS's quality performance standard, the gate to its "
               "track's full sharing rate.",
    "cahps_avg": "Average of the CAHPS for MIPS summary survey measures, excluding CAHPS-7, "
                 "which CMS did not score for PY2025.",
}
# Names used in the multi-year summary sentence.
MY_SHORT = {"savings_rate": "savings rate", "shared_savings": "shared savings PMPY",
            "final_adj": "benchmark adjustment", "reg_adj": "regional adjustment",
            "per_capita_exp": "per-capita expenditure", "n_beneficiaries": "assigned beneficiaries",
            "risk_ratio_by3_py": "risk score ratio", "expense_trend_by3_py": "medical expense trend",
            "quality_score": "quality score", "readmits_proxy": "readmissions",
            "cahps_avg": "patient experience (CAHPS)"}
# Smallest percentile move the summary calls out.
MY_MIN_MOVE = 5


def my_cell_r(y: dict, key: str) -> dict | None:
    """The ranked comparison for one metric in one year (shared savings ranks PMPY)."""
    if key == "shared_savings":
        s = y.get("shared_savings")
        return {**s, "value": s["total"]} if s else None
    return y["metrics"].get(key)


def my_delta(key: str, unit, prev: float | None, last: float | None) -> str:
    """Raw change in the metric's own unit: '+1.2 pts', '+$54', '+1,234'."""
    if prev is None or last is None:
        return ""
    d = last - prev
    sign = "+" if d >= 0 else "-"
    if key == "shared_savings":
        return f"{sign}{fmt_money_short(abs(d))}"
    if unit == "%":
        return f"{sign}{abs(d):.2f} pts"
    if unit == "pct_ratio":
        return f"{sign}{abs(d) * 100:.2f} pts"
    if unit in ("$", "$pmpy"):
        return f"{sign}${abs(d):,.0f}"
    if unit in ("lives", "per 1k"):
        return f"{sign}{abs(d):,.0f}" if round(abs(d)) else "0"
    if unit == "days":
        return f"{sign}{abs(d):.1f} days"
    return f"{sign}{abs(d):.2f}"


def my_change_cell(key: str, unit, prev: dict | None, last: dict | None,
                   note: str | None = None) -> str:
    """Last-year change, colored by the move in direction-adjusted percentile."""
    if note:
        return f'<td class="chg"><span class="chg-n">{html.escape(note)}</span></td>'
    pp = prev.get("performance_pct") if prev else None
    lp = last.get("performance_pct") if last else None
    raw = my_delta(key, unit, prev.get("value") if prev else None,
                   last.get("value") if last else None)
    if pp is None or lp is None:
        return f'<td class="chg"><span class="chg-n">{raw or "—"}</span></td>'
    d = round(lp) - round(pp)
    tier, arrow = (("good", "▲") if d > 0 else ("bad", "▼") if d < 0 else ("neut", "▬"))
    pct = (f"up {d} vs peers" if d > 0 else f"down {-d} vs peers" if d < 0
           else "no change vs peers")
    return (f'<td class="chg"><span class="k-word t-{tier}">{arrow} {pct}</span>'
            f'<div class="chg-raw">{raw}</div></td>')


def pm_lines(s: dict | None) -> list[str]:
    """Hover lines giving shared savings per member per year and per month."""
    if not s or s.get("pmpy") is None:
        return []
    return [f"PMPY: {fmt(s['pmpy'], '$')} · PMPM: {'-' if s['pmpm'] < 0 else ''}"
            f"${abs(s['pmpm']):,.2f}",
            f"Per CMS person-year ({s['person_years']:,.0f}): beneficiaries counted only for "
            f"the months they were assigned"]


def my_year_cell(r: dict | None, unit, group: str, value_text: str | None = None,
                 tag: str = "", extra: list[str] = ()) -> str:
    """Value on top, the colored rating pill beneath; hover shows the year's group stats."""
    value = value_text if value_text is not None else fmt(r.get("value") if r else None, unit)
    tag_html = f'<div class="yr-tag">{html.escape(tag)}</div>' if tag else ""
    if not r or r.get("performance_pct") is None:
        why = (r or {}).get("unavailable") or "No comparison available"
        pill = f'<span class="k-word t-neut">{"Not published" if "published" in why else "No data"}</span>'
        return (f'<td class="yr" title="{html.escape(why)}"><div class="yr-v">{value}</div>'
                f'{pill}{tag_html}</td>')
    _track, word = rating(r["performance_pct"], r["cohort_n"] < engine.MIN_REGIONAL_N)
    tip = "&#10;".join([rank_tip(r, unit, group)] + [html.escape(t) for t in extra])
    return (f'<td class="yr" title="{tip}"><div class="yr-v">{value}</div>'
            f'{word}{tag_html}</td>')


def my_header(years: list[dict], pick: str) -> tuple[str, list[str]]:
    """Year column headers naming each year's group; 🔄 where the group changed."""
    cells, groups, prev = [], [], None
    for y in years:
        g = group_label(y["cohort"], y["group"])
        groups.append(g)
        moved = prev is not None and g != prev
        mark = (f' <span title="Peer group changed from {html.escape(prev)}">🔄</span>'
                if moved else "")
        cells.append(f'<th>PY{y["year"]}{mark}<br><span style="font-weight:400">'
                     f'{html.escape(g)}</span></th>')
        prev = g
    return "".join(cells), groups


def multi_year_table(years: list[dict], pick: str) -> str:
    head_years, groups = my_header(years, pick)
    two = len(years) >= 2
    prev_y = years[-2] if two else None
    last_y = years[-1]
    head = (f'<tr><th class="txt">Metric</th>{head_years}'
            + (f'<th>Change vs PY{prev_y["year"]}</th>' if two else "") + "</tr>")
    rows, section = [], None
    for key, label, unit, hib, sec in MY_ROWS:
        if sec != section:
            section = sec
            title = {"BY3": "Since benchmark year 3 (ranked within the same BY3 vintage)"}.get(sec, sec)
            rows.append(f'<tr class="sec"><td colspan="{len(years) + 2}">{title}</td></tr>')
        desc = MY_DESC.get(key) or engine.ALL_DEFS.get(key, {}).get("description", "")
        tags = ["lower is better"] if hib is False else []
        cells, prev_by3 = [], None
        for y, g in zip(years, groups):
            if key == "met_qps":
                st_ = y.get("met_qps")
                alt = " (alt. met)" if st_ == "No" and y.get("met_alt_qps") == "Yes" else ""
                cells.append(f'<td class="yr">{yes_no(st_)}<div class="yr-tag">{alt}</div></td>')
                continue
            r = my_cell_r(y, key)
            tag = ""
            if sec == "BY3":
                if prev_by3 is not None and y["by3_year"] != prev_by3:
                    tag = f"🔄 New BY3 ({y['by3_year']})"
                prev_by3 = y["by3_year"]
            value_text = None
            extra = []
            if key == "shared_savings" and r:
                value_text = fmt_money_short(r["total"])
                extra = pm_lines(r)
            cells.append(my_year_cell(r, unit, g, value_text, tag, extra))
        change = ""
        if two:
            if key == "met_qps":
                a, b = prev_y.get("met_qps"), last_y.get("met_qps")
                text = ("Still met" if a == b == "Yes" else "Still missed" if a == b == "No"
                        else "Now met" if b == "Yes" else "Now missed" if b == "No" else "—")
                tier = {"Now met": "good", "Now missed": "bad"}.get(text, "neut")
                change = f'<td class="chg"><span class="k-word t-{tier}">{text}</span></td>'
            else:
                note = ("New BY3 base: not comparable" if sec == "BY3"
                        and prev_y["by3_year"] != last_y["by3_year"] else None)
                change = my_change_cell(key, unit, my_cell_r(prev_y, key), my_cell_r(last_y, key), note)
        rows.append(f"<tr>{name_cell(label, tags, desc)}{''.join(cells)}{change}</tr>")
    return (f'<div class="swipe">Swipe the table sideways to see every year →</div>'
            f'<div class="mywrap"><table class="bm my"><thead>{head}</thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>').replace("$", "&#36;")


def my_detail_table(per_year: list[tuple[dict, dict]], items: list[tuple[str, str, str, bool]],
                    pick: str) -> str:
    """Same layout for a family of metrics: per_year is [(year dict, {key: r})]."""
    years = [y for y, _ in per_year]
    head_years, groups = my_header(years, pick)
    two = len(per_year) >= 2
    head = (f'<tr><th class="txt">Metric</th>{head_years}'
            + (f'<th>Change vs PY{years[-2]["year"]}</th>' if two else "") + "</tr>")
    rows = []
    for key, label, unit, hib in items:
        cells = "".join(my_year_cell(rs.get(key), unit, g) for (_y, rs), g in zip(per_year, groups))
        change = (my_change_cell(key, unit, per_year[-2][1].get(key), per_year[-1][1].get(key))
                  if two else "")
        tags = ["lower is better"] if hib is False else []
        rows.append(f"<tr>{name_cell(label, tags)}{cells}{change}</tr>")
    return (f'<div class="mywrap"><table class="bm my"><thead>{head}</thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>').replace("$", "&#36;")


def multi_year_takeaway(years: list[dict], pick: str, name: str) -> str:
    """Two or three sentences: savings path, the quality gate history, last year's movers."""
    name = html.escape(name)
    first, last = years[0], years[-1]
    if len(years) == 1:
        return (f'<div class="takeaway t-neut"><b>{name} has results for PY{last["year"]} only</b>, '
                f'so there is no history to compare yet.</div>')
    g = group_label(last["cohort"], last["group"])

    def sr(y):
        r = y["metrics"]["savings_rate"]
        p = r.get("performance_pct")
        return fmt(r.get("value"), "%") + (f" ({perf_word(p).lower()}, {better(p)})" if p is not None else "")

    lp = last["metrics"]["savings_rate"].get("performance_pct")
    fp = first["metrics"]["savings_rate"].get("performance_pct")
    moved = None if lp is None or fp is None else round(lp) - round(fp)
    if moved is None:
        tone, standing = "neut", ""
    elif moved >= MY_MIN_MOVE:
        tone, standing = "good", f", up {moved} percentile points against its peers"
    elif moved <= -MY_MIN_MOVE:
        tone, standing = "bad", f", down {-moved} percentile points against its peers"
    else:
        tone, standing = "mid", ", about the same standing against its peers"
    s1 = (f"<b>{name}'s savings rate went from {sr(first)} in PY{first['year']} to "
          f"{sr(last)} in PY{last['year']}{standing}</b>. Each year is ranked against its own "
          f"peer group (latest: {html.escape(g)}).")
    missed = [y["year"] for y in years if y.get("met_qps") == "No"]
    s2 = (f"It met CMS's quality performance standard in every year shown." if not missed
          else f"It missed CMS's quality performance standard in "
               + ", ".join(f"PY{x}" for x in missed) + ".")
    prev = years[-2]
    moves = []
    for key, label, unit, hib, sec in MY_ROWS:
        if key == "met_qps" or (sec == "BY3" and prev["by3_year"] != last["by3_year"]):
            continue
        a, b = my_cell_r(prev, key), my_cell_r(last, key)
        if a and b and a.get("performance_pct") is not None and b.get("performance_pct") is not None:
            moves.append((round(b["performance_pct"]) - round(a["performance_pct"]), MY_SHORT[key],
                          a["performance_pct"], b["performance_pct"]))
    s3 = ""
    if moves:
        up, down = max(moves), min(moves)
        parts = []
        if up[0] >= MY_MIN_MOVE:
            parts.append(f"the biggest gain is {up[1]} (better than {up[2]:.0f}% → {up[3]:.0f}% of peers)")
        if down[0] <= -MY_MIN_MOVE:
            parts.append(f"the biggest drop is {down[1]} (better than {down[2]:.0f}% → {down[3]:.0f}% of peers)")
        if parts:
            s3 = f"Since PY{prev['year']}, " + " and ".join(parts) + "."
    if prev["by3_year"] != last["by3_year"]:
        s3 += (f" Its BY3 moved to {last['by3_year']} with a new agreement, so expense trend "
               f"and risk score ratio restart from a new base in PY{last['year']}.")
    return f'<div class="takeaway t-{tone}">{s1} {s2} {s3}</div>'.replace("$", "&#36;")



# ---------------------------------------------------------------- parent organization view
def private_orgs() -> dict:
    """Parent-organization lists kept out of the public repo, from Streamlit secrets:

    [parent_orgs."Org name"]
    acos = ["A1234", ...]
    optional = { "Label" = ["A5678", ...] }
    """
    try:
        raw = st.secrets.get("parent_orgs", {})
    except Exception:
        return {}
    return json.loads(json.dumps(raw, default=dict))


ORG_WEIGHT_NOTE = ("Values are averages weighted by assigned beneficiaries. Percentiles are the "
                   "beneficiary-weighted average of each member ACO's percentile against its own "
                   "peer group (the Compare against choice above; BY3 ratios against same-vintage "
                   "peers).")


def org_box(label: str, value: str, pct: float | None, sub: str, tip: str) -> str:
    """Headline box for a rolled-up metric; the rating comes from the weighted percentile."""
    rating_html = ("".join(rating(pct)) if pct is not None
                   else '<div class="k-sub">No comparison available</div>')
    return (f'<div class="kpi" title="{html.escape(tip)}"><div class="k-lbl">{html.escape(label)}'
            f'</div><div class="k-val">{value}</div>{rating_html}'
            f'<div class="k-sub">{html.escape(sub)}</div></div>')


def org_headline_boxes(op: dict) -> str:
    m, n = op["metrics"], op["n_acos"]
    sav = op["shared_savings"]
    boxes = [org_box("Savings Rate", fmt(m["savings_rate"]["value"], "%"),
                     m["savings_rate"]["performance_pct"], f"Weighted · {n} ACOs", ORG_WEIGHT_NOTE),
             org_box("Shared Savings / Losses", fmt_money_short(sav["total"]), sav["performance_pct"],
                     f'{fmt(sav["pmpy"], "$")} PMPY · {sav["earned"]} of {n} '
                     f'earned', "\n".join(pm_lines(sav) + [
                         "Member ACOs' earned shared savings minus any shared losses they owe "
                         "(CMS payments, not gross savings). Rated on each member's savings PMPY. "
                         + ORG_WEIGHT_NOTE]))]
    for key, label in (("quality_score", "Quality Score"),
                       ("expense_trend_by3_py", "Medical Expense Trend (BY3 → PY)"),
                       ("risk_ratio_by3_py", "Risk Score Ratio (BY3 → PY)"),
                       ("final_adj", "Benchmark Adjustment ($ PMPY)")):
        if key == "final_adj" and m["final_adj"]["value"] is None:
            key, label = "reg_adj", "Regional Adjustment ($ PMPY)"
        sub = (f'{op["met_qps"]} of {n} met the standard' if key == "quality_score"
               else "Same-vintage ranks · weighted" if "by3" in key else f"Weighted · {n} ACOs")
        boxes.append(org_box(label, fmt(m[key]["value"], m[key]["unit"]),
                             m[key]["performance_pct"], sub, ORG_WEIGHT_NOTE))
    return f'<div class="kpis">{"".join(boxes)}</div>'.replace("$", "&#36;")


def org_takeaway(org: str, op: dict, py: int) -> str:
    """Two sentences: the money and the weighted rank, then the quality gate and the spread."""
    o, m, sav, n = html.escape(org), op["metrics"], op["shared_savings"], op["n_acos"]
    p = m["savings_rate"]["performance_pct"]
    rank = f", {perf_word(p).lower()} and {better(p)}" if p is not None else ""
    total = sav["total"]
    if sav["owed"]:
        money = (f"earned {fmt_money_short(sav['earned_total'])} in shared savings while "
                 f"{sav['owed']} member{'s' if sav['owed'] > 1 else ''} owed "
                 f"{fmt_money_short(sav['owed_total'])} in shared losses, "
                 f"{fmt_money_short(total)} combined")
    else:
        money = (f"earned {fmt_money_short(total)} in shared savings" if total > 0
                 else "earned no shared savings")
    tone = perf_tier(p) if p is not None else "neut"
    first = (f"<b>{o}'s {n} ACOs ({op['n_beneficiaries']:,.0f} assigned beneficiaries) {money} "
             f"for PY{py}</b>, on a weighted savings rate of {fmt(m['savings_rate']['value'], '%')}"
             f"{rank}.")
    ranked = [(mm["metrics"]["savings_rate"].get("performance_pct"), mm["aco_name"])
              for mm in op["members"]
              if mm["metrics"]["savings_rate"].get("performance_pct") is not None]
    spread = ""
    if len(ranked) >= 2:
        (lo, lo_n), (hi, hi_n) = min(ranked), max(ranked)
        spread = (f" Savings rates range from {html.escape(lo_n)} ({better(lo)}) to "
                  f"{html.escape(hi_n)} ({better(hi)}).")
    second = (f"{sav['earned']} of {n} earned shared savings and {op['met_qps']} of {n} met "
              f"CMS's quality performance standard.{spread}")
    return f'<div class="takeaway t-{tone}">{first} {second}</div>'.replace("$", "&#36;")


def org_pct_td(pct: float | None, note: str = "") -> str:
    if pct is None:
        return (f'<td class="pct" title="{html.escape(note or "No comparison")}">'
                f'<span class="k-word t-neut">{"Total" if note == "total" else "No data"}</span></td>')
    track, word = rating(pct)
    return f'<td class="pct" title="{html.escape(ORG_WEIGHT_NOTE)}"><div class="rate">{track}{word}</div></td>'


def org_benchmark_table(op: dict) -> str:
    """ACO Performance's financial table, rolled up."""
    rows = []
    for key in FIN_ORDER:
        m = op["metrics"].get(key)
        if not m:
            continue
        tags = ["BY3"] if m.get("vintage_sensitive") else []
        if m["n_reporting"] < op["n_acos"] and key != "n_beneficiaries":
            tags.append(f'{m["n_reporting"]} of {op["n_acos"]} ACOs')
        rows.append(table_row(name_cell(m["label"], tags, m["description"]),
                              fmt(m["value"], m["unit"]),
                              org_pct_td(m["performance_pct"],
                                         "total" if key == "n_beneficiaries" else "")))
    return rank_table("Weighted percentile", f'{op["n_acos"]} member ACOs', rows)


def track_name(t: str) -> str:
    """'ENHANCED' -> 'Enhanced', 'BASIC-A' -> 'Basic A'."""
    if t == "ENHANCED":
        return "Enhanced"
    return t.replace("BASIC-", "Basic ") if t.startswith("BASIC-") else t


MAX_STATES_SHOWN = 6

ADJ_SHORT = {"Regional Adjustment": "Regional", "Prior Savings Adjustment": "Prior savings",
             "Population Adjustment": "Population", "No Adjustment": "None applied",
             "Not published": "Type not published"}

ORG_MEMBER_COLS = [("savings_rate", "Savings Rate", "%"), ("shared_savings", "Shared Savings", "$"),
                   ("quality_score", "Quality Score", "%"),
                   ("expense_trend_by3_py", "Expense Trend", "pct_ratio"),
                   ("risk_ratio_by3_py", "Risk Ratio", "pct_ratio")]


def org_member_table(op: dict) -> str:
    """One row per member ACO (largest first), each metric rated against its own peers."""
    py = op["performance_year"]
    states = engine.aco_states(py)
    all_states = sorted({s_ for mm in op["members"] for s_ in states.get(mm["aco_id"], [])})
    cols = (["Beneficiaries", "Track", "BY3", "Savings Rate", "Shared Savings",
             "Benchmark Adjustment ($&nbsp;PMPY)"] + [l for k, l, _u in ORG_MEMBER_COLS
                                        if k not in ("savings_rate", "shared_savings")]
            + ["Met quality standard"])
    head = '<tr><th class="txt">ACO</th>' + "".join(f"<th>{c}</th>" for c in cols) + "</tr>"

    def cell(text: str, tag: str = "", title: str = "") -> str:
        tag_html = f'<div class="yr-tag">{html.escape(tag)}</div>' if tag else ""
        return (f'<td class="yr" title="{html.escape(title)}"><div class="yr-v">{text}</div>'
                f'{tag_html}</td>')

    def org_cell(r: dict | None, text: str, tag: str = "", extra: list[str] = ()) -> str:
        word = rating(r["performance_pct"])[1] if r and r.get("performance_pct") is not None else ""
        tip = "\n".join([ORG_WEIGHT_NOTE, *extra])
        tag_html = f'<div class="yr-tag">{html.escape(tag)}</div>' if tag else ""
        return (f'<td class="yr" title="{html.escape(tip)}"><div class="yr-v">{text}</div>'
                f'{word}{tag_html}</td>')

    m, sav = op["metrics"], op["shared_savings"]
    adj_key = adjustment_key({"metrics": m})
    vintages: dict[int, int] = {}
    for mm in op["members"]:
        if mm["by3_year"]:
            vintages[int(mm["by3_year"])] = vintages.get(int(mm["by3_year"]), 0) + 1
    tracks_tip = " · ".join(f"{track_name(t)}: {n}" for t, n in op["tracks"].items())
    by3_tip = " · ".join(f"BY3 {y}: {n}" for y, n in sorted(vintages.items()))
    adj_mix = " · ".join(f"{ADJ_SHORT.get(t, t)} {n}" for t, n in op["adj_types"].items())
    total = [f'<td><b>Organization (weighted)</b><div class="yr-tag">{len(all_states)} '
             f'state{"s" if len(all_states) != 1 else ""}</div></td>',
             cell(f'{op["n_beneficiaries"]:,.0f}'),
             cell(f'{len(op["tracks"])} track{"s" if len(op["tracks"]) != 1 else ""}', "", tracks_tip),
             cell(f'{len(vintages)} BY3 year{"s" if len(vintages) != 1 else ""}', "", by3_tip),
             org_cell(m["savings_rate"], fmt(m["savings_rate"]["value"], "%")),
             org_cell(sav, fmt_money_short(sav["total"]), "", pm_lines(sav)),
             org_cell(m[adj_key], fmt(m[adj_key]["value"], "$"), adj_mix)]
    for key, _l, unit in ORG_MEMBER_COLS:
        if key not in ("savings_rate", "shared_savings"):
            total.append(org_cell(m[key], fmt(m[key]["value"], unit)))
    total.append(cell(f'{op["met_qps"]} of {op["n_acos"]}'))
    rows = [f'<tr class="tot">{"".join(total)}</tr>']

    for mm in sorted(op["members"], key=lambda x: -(x["n"] or 0)):
        group = group_label(mm["cohort"], mm["metrics"]["savings_rate"].get("cohort_value") or "")
        sts = states.get(mm["aco_id"], [])
        # Long multi-state lists are cut to keep rows short; hover shows them all.
        shown = ", ".join(sts[:MAX_STATES_SHOWN]) + (
            f" +{len(sts) - MAX_STATES_SHOWN} more" if len(sts) > MAX_STATES_SHOWN else "")
        s = mm["shared_savings"]
        owed = bool(s and s["total"] is not None and s["total"] < 0)
        rate = mm["loss_rate"] if owed else mm["share_rate"]
        rate_tag = (f'{"Loss" if owed else "Share"} rate {rate:.0f}%' if rate is not None
                    else "Rate not published")
        by3 = mm["by3_year"]
        adj_m = mm["metrics"][adj_key]
        adj_type = (mm["final_adj_type"] if adj_key == "final_adj"
                    else "Regional (applied type not published)")
        cells = [f'<td title="{html.escape(", ".join(sts) or "States not listed")}">'
                 f'{html.escape(mm["aco_name"])}<div class="yr-tag">{mm["aco_id"]}</div>'
                 f'<div class="yr-tag">{html.escape(shown or "States not listed")}</div></td>',
                 cell(fmt(mm["n"], "lives")),
                 cell(html.escape(track_name(mm["track"] or "—")), rate_tag,
                      "Final sharing rate CMS applied (after quality)" if not owed
                      else "Final loss sharing rate CMS applied"),
                 cell(str(int(by3)) if by3 else "—",
                      f'{py - int(by3)} yr before PY' if by3 else ""),
                 my_year_cell(mm["metrics"]["savings_rate"], "%", group),
                 my_year_cell({**s, "value": s["total"]} if s else None, "$", group,
                              fmt_money_short(s["total"]) if s else None,
                              extra=pm_lines(s) if s else []),
                 my_year_cell(adj_m, "$pmpy", group, tag=ADJ_SHORT.get(adj_type, adj_type))]
        for key, _l, unit in ORG_MEMBER_COLS:
            if key not in ("savings_rate", "shared_savings"):
                cells.append(my_year_cell(mm["metrics"][key], unit, group))
        cells.append(f'<td class="yr">{yes_no(mm["met_qps"])}</td>')
        rows.append(f'<tr>{"".join(cells)}</tr>')
    return (f'<div class="swipe">Swipe the table sideways to see every column →</div>'
            f'<div class="mywrap"><table class="bm my org"><thead>{head}</thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>').replace("$", "&#36;")


# The four metrics that move shared-savings dollars, and the medical expense detail behind them.
DOLLAR_DRIVERS = [("final_adj", "benchmark adjustment"), ("expense_trend_by3_py", "medical expense trend"),
                  ("risk_ratio_by3_py", "risk score ratio"), ("quality_score", "quality score")]
MEDEX_LEVERS = [("per_capita_exp", "per-capita cost"), ("admits_per_1000", "inpatient admissions"),
                ("ed_visits_per_1000", "ED visits"), ("snf_admits_per_1000", "SNF admissions"),
                ("snf_los", "SNF length of stay"), ("readmits_proxy", "readmissions"),
                ("pc_services_per_1000", "primary care visits")]
# Kept for the organization commentary payload.
ORG_LEVERS = DOLLAR_DRIVERS + MEDEX_LEVERS


# What each dollar driver means for savings when it is ahead of (tailwind) or behind (headwind)
# peers. Percentiles are direction-adjusted, so "ahead" is always the favorable side.
DRIVER_MEANING = {
    "benchmark adjustment": ("a larger adjustment than most peers raises the spending target",
                             "a smaller adjustment than most peers leaves less room to save"),
    "medical expense trend": ("cost has grown more slowly than peers' since BY3",
                              "cost has grown faster than peers' since BY3, eating into savings"),
    "risk score ratio": ("documented risk grew more than peers', lifting the benchmark",
                         "documented risk grew less than peers', holding the benchmark down"),
    "quality score": ("strong quality protects the full sharing rate",
                      "weak quality relative to peers puts the sharing rate at risk"),
}


def _driver_bullets(get, adj_key: str, weighted: bool = False) -> list[str]:
    """Executive read of the four dollar drivers: tailwinds (ahead of peers), headwinds (behind),
    and what is in line, then the medical expense levers. `get(key)` returns a dict with value,
    unit and performance_pct (direction-adjusted)."""
    tail, head, even = [], [], []
    for key, name in DOLLAR_DRIVERS:
        r = get(adj_key if key == "final_adj" else key)
        p = (r or {}).get("performance_pct")
        if not r or r.get("value") is None or p is None:
            continue
        val = fmt(r["value"], r.get("unit")) + (" PMPY" if r.get("unit") == "$pmpy" else "")
        good, bad = DRIVER_MEANING[name]
        tier = perf_tier(p)
        if tier == "good":
            tail.append(f"<b>{name}</b> ({val}, {better(p)}): {good}")
        elif tier == "bad":
            head.append(f"<b>{name}</b> ({val}, {better(p)}): {bad}")
        else:
            even.append(f"{name} ({val}, {better(p)})")
    w = " (weighted)" if weighted else ""
    bullets = []
    if tail:
        bullets.append(f"<b>Tailwinds{w}:</b> " + "; ".join(tail) + ".")
    if head:
        bullets.append(f"<b>Headwinds{w}:</b> " + "; ".join(head) + ".")
    if even:
        bullets.append(f"<b>In line with peers{w}:</b> " + "; ".join(even) + ".")
    levers = [(get(k).get("performance_pct"), name) for k, name in MEDEX_LEVERS
              if get(k) and get(k).get("performance_pct") is not None]
    strong = sorted((x for x in levers if round(x[0]) >= 60), reverse=True)[:3]
    weak = sorted(x for x in levers if round(x[0]) < 40)[:3]
    lev = lambda xs: ", ".join(f"{name} ({better(p)})" for p, name in xs)
    if strong or weak:
        bits = ([f"ahead of peers on {lev(strong)}"] if strong else []) + \
               ([f"behind on {lev(weak)}"] if weak else [])
        bullets.append("<b>Medical expense detail:</b> " + "; ".join(bits) + ".")
    return bullets


def _driver_box(bullets: list[str]) -> str:
    if not bullets:
        return ""
    items = "".join(f"<li>{b}</li>" for b in bullets)
    return (f'<div class="takeaway t-neut"><b>What\'s Driving Performance</b><ul style="margin:6px '
            f'0 0 18px;padding:0">{items}</ul></div>').replace("$", "&#36;")


ADJ_PARTS = (("reg_adj", "regional"), ("prior_sav_adj", "prior savings"), ("pop_adj", "population"))


def benchmark_sentence(rep: dict, pick: str) -> str:
    """Which adjustment CMS applied and why, and how the applied and regional adjustments rank."""
    mets, kind = rep["metrics"], rep["aco"].get("final_adj_type") or "Not published"

    def ranked(key: str) -> str:
        c = mets[key]["comparisons"].get(pick) or {}
        p = c.get("performance_pct")
        return f"{perf_word(p).lower()}, {better(p)}" if p is not None else ""
    vals = {lbl: mets[k]["value"] for k, lbl in ADJ_PARTS if mets[k]["value"] is not None}
    money = lambda v: fmt(v, "$") + " PMPY"
    reg = vals.get("regional")
    if kind == "Not published":
        if reg is None:
            return ""
        r = ranked("reg_adj")
        return (f"CMS didn't publish which adjustment it applied this year; the regional "
                f"adjustment is {money(reg)}" + (f" ({r})." if r else "."))
    if kind == "No Adjustment":
        items = [f"its {lbl} adjustment ({money(v)})" for lbl, v in vals.items()]
        if len(items) >= 2:
            first = (f"CMS applied no adjustment, since neither {', '.join(items[:-1])} nor "
                     f"{items[-1]} was positive.")
        elif items:
            first = f"CMS applied no adjustment, since {items[0]} was not positive."
        else:
            first = "CMS applied no adjustment."
    else:
        chosen = kind.replace(" Adjustment", "").lower().replace("prior savings", "prior savings")
        amount = vals.get(chosen)
        others = [(lbl, v) for lbl, v in vals.items() if lbl != chosen]
        if not others:
            first = (f"CMS applied the {chosen} adjustment ({money(amount)}), the only one "
                     f"available to this ACO" + (" (agreements that started before 2024 get only "
                                                 "the regional adjustment)." if chosen == "regional"
                                                 else "."))
        else:
            vs = " and ".join(f"the {lbl} adjustment ({money(v)})" for lbl, v in others)
            first = (f"CMS applied the {chosen} adjustment ({money(amount)}) because it is larger "
                     f"than {vs}.")
    applied, r = ranked("final_adj"), (ranked("reg_adj") if reg is not None else "")
    if kind == "Regional Adjustment" and applied and r:
        second = (f" As applied, it is {applied}; on the regional adjustment alone, it is {r}.")
    else:
        second = (f" The applied adjustment is {applied}." if applied and kind != "No Adjustment"
                  else "")
        if r:
            second += f" Its regional adjustment on its own is {r}."
    return first + second


def aco_drivers(rep: dict, pick: str, savings: dict | None, aco_id: str, py: int) -> str:
    """Single ACO: the dollar drivers, medical expense levers, how much it keeps, the benchmark."""
    def get(key):
        m = rep["metrics"].get(key)
        if not m:
            return None
        return {**(m["comparisons"].get(pick) or {}), "value": m["value"], "unit": m["unit"]}
    bullets = _driver_bullets(get, adjustment_key(rep))
    row = engine.get_aco(aco_id, py) or {}
    total = (savings or {}).get("total")
    a = rep["aco"]
    if total is not None and total < 0:
        rate = engine._num(row.get("FinalLossRate"))
        keep = (f"it is liable for {rate:.0f}% of its losses" if rate is not None else "")
    else:
        rate = rep["metrics"]["share_rate"]["value"]
        keep = (f"it keeps {rate:.0f}% of any savings it generates" if rate is not None else "")
    if keep:
        bullets.append(f"<b>Sharing:</b> {keep} ({track_name(a.get('track') or '')} track, "
                       f"after CMS's quality adjustment).")
    bench = benchmark_sentence(rep, pick)
    if bench:
        bullets.append(f"<b>Benchmark:</b> {bench}")
    flex = a.get("pc_flex") or {}
    if flex.get("adjustment"):
        bullets.append(f"<b>PC Flex:</b> a {fmt_money_short(flex['adjustment'])} settlement "
                       f"adjustment is paid on top of its shared savings.")
    return _driver_box(bullets)


def org_drivers(op: dict) -> str:
    """Organization: where the dollars come from, the weighted dollar drivers and medical expense
    levers, how CMS set the benchmarks, and which members lag."""
    m, sav, n = op["metrics"], op["shared_savings"], op["n_acos"]
    bullets = []
    pos = sorted((mm for mm in op["members"] if ((mm["shared_savings"] or {}).get("total") or 0) > 0),
                 key=lambda mm: -mm["shared_savings"]["total"])
    if len(pos) >= 2 and sav["earned_total"]:
        top = pos[:3]
        share = sum(mm["shared_savings"]["total"] for mm in top) / sav["earned_total"]
        names = ", ".join(f'{html.escape(mm["aco_name"])} ({fmt_money_short(mm["shared_savings"]["total"])})'
                          for mm in top)
        size = sum(mm["n"] or 0 for mm in top) / op["n_beneficiaries"] if op["n_beneficiaries"] else 0
        bullets.append(f"<b>Where the dollars come from:</b> the top {len(top)} members, {names}, "
                       f"earned {share:.0%} of the shared savings with {size:.0%} of the "
                       f"beneficiaries.")
    adj_key = "final_adj" if m["final_adj"]["value"] is not None else "reg_adj"
    bullets += _driver_bullets(lambda k: m.get(k), adj_key, weighted=True)
    adj = op["adj_types"]
    ra = m["reg_adj"]
    if adj and "Not published" in adj and ra.get("value") is not None \
            and ra.get("performance_pct") is not None:
        bullets.append(f"<b>Benchmark:</b> CMS didn't publish which adjustment it applied this "
                       f"year; the weighted regional adjustment is {fmt(ra['value'], '$')} PMPY "
                       f"({perf_word(ra['performance_pct']).lower()}, {better(ra['performance_pct'])}).")
    if adj and "Not published" not in adj:
        phrase = {"Regional Adjustment": "the regional adjustment",
                  "Prior Savings Adjustment": "the prior savings adjustment",
                  "Population Adjustment": "the population adjustment"}
        applied = [(phrase[t], c) for t, c in adj.items() if t in phrase]
        mix = ", ".join(f"{p_} to {c} member{'s' if c != 1 else ''}" for p_, c in applied)
        if adj.get("No Adjustment"):
            mix += f"{', and ' if mix else ''}none to {adj['No Adjustment']}"
        text = f"CMS applied {mix}."
        fa, ra = m["final_adj"], m["reg_adj"]
        if fa.get("value") is not None and fa.get("performance_pct") is not None:
            text += (f" The weighted applied adjustment is {fmt(fa['value'], '$')} PMPY "
                     f"({perf_word(fa['performance_pct']).lower()}, {better(fa['performance_pct'])}).")
        if ra.get("value") is not None and ra.get("performance_pct") is not None:
            text += (f" The weighted regional adjustment on its own is {fmt(ra['value'], '$')} PMPY "
                     f"({perf_word(ra['performance_pct']).lower()}, {better(ra['performance_pct'])}).")
        bullets.append(f"<b>Benchmark:</b> {text}")
    lag = sorted((mm for mm in op["members"]
                  if (mm["metrics"]["savings_rate"].get("performance_pct") or 100) < 25),
                 key=lambda mm: mm["metrics"]["savings_rate"]["performance_pct"])
    if lag:
        def why(mm):
            k_adj = "final_adj" if mm["metrics"]["final_adj"].get("value") is not None else "reg_adj"
            cands = [(mm["metrics"][k_adj if k == "final_adj" else k].get("performance_pct"), name)
                     for k, name in DOLLAR_DRIVERS]
            cands = [c for c in cands if c[0] is not None]
            return f"; weakest driver: {min(cands)[1]}, {better(min(cands)[0])}" if cands else ""
        names = "; ".join(f'{html.escape(mm["aco_name"])} (savings rate '
                          f'{better(mm["metrics"]["savings_rate"]["performance_pct"])}{why(mm)})'
                          for mm in lag[:3])
        bullets.append(f"<b>Lagging members:</b> {len(lag)} of {n} sit in the bottom quarter of "
                       f"their peers on savings rate: {names}"
                       + (f", and {len(lag) - 3} more." if len(lag) > 3 else "."))
    return _driver_box(bullets)


def org_payload(org: str, op: dict) -> str:
    """Compact JSON for the organization commentary prompt."""
    pick = lambda r: {"value": r.get("value"), "weighted_pct": r.get("performance_pct")}
    return json.dumps({
        "organization": org, "performance_year": op["performance_year"],
        "n_acos": op["n_acos"], "beneficiaries": op["n_beneficiaries"],
        "tracks": op["tracks"], "benchmark_adjustment_types": op["adj_types"],
        "met_quality_standard": op["met_qps"],
        "shared_savings": {k: op["shared_savings"].get(k) for k in
                           ("total", "earned_total", "owed_total", "earned", "owed", "pmpy",
                            "pmpm", "performance_pct")},
        "weighted_metrics": {k: pick(v) for k, v in op["metrics"].items()},
        "members": [{
            "aco_id": mm["aco_id"], "name": mm["aco_name"], "beneficiaries": mm["n"],
            "track": mm["track"], "by3_year": mm["by3_year"], "share_rate": mm["share_rate"],
            "loss_rate": mm["loss_rate"], "benchmark_adjustment_type": mm["final_adj_type"],
            "met_quality_standard": mm["met_qps"],
            "shared_savings": (mm["shared_savings"] or {}).get("total"),
            "metrics": {k: {"value": mm["metrics"][k].get("value"),
                            "pct": mm["metrics"][k].get("performance_pct")}
                        for k in ["savings_rate", *[k for k, _n in ORG_LEVERS]]},
        } for mm in sorted(op["members"], key=lambda x: -(x["n"] or 0))],
    }, default=str)


# ---------------------------------------------------------------- organization trends
# (key, label, unit, higher_is_better, kind, section) for the organization trend table.
# Medical expense rows shown in the organization trend table; the rest go in "All categories".
ORG_EXPENSE_COST = ["cap_inp_all", "cap_opd", "cap_pb", "cap_snf", "cap_hha", "cap_hospice",
                    "cap_dme"]
ORG_EXPENSE_UTIL = ["util_adm", "util_ed_visits", "util_ed_hosp", "util_snf_adm", "util_snf_los",
                    "util_em_total"]
ORG_TREND_ROWS = [
    ("n_acos", "Member ACOs", "count", None, "count", "Membership"),
    ("n_beneficiaries", "Assigned Beneficiaries", "lives", None, "count", "Membership"),
    ("savings_rate", "Savings Rate", "%", True, "metric", "Financial"),
    ("shared_savings", "Shared Savings / Losses", "$", True, "savings", "Financial"),
    ("final_adj", "Benchmark Adjustment ($ PMPY)", "$pmpy", True, "metric", "Financial"),
    ("reg_adj", "Regional Adjustment ($ PMPY)", "$pmpy", True, "metric", "Financial"),
    ("risk_ratio_by3_py", "Risk Score Ratio (BY3 → PY)", "pct_ratio", True, "by3", "Risk"),
    ("expense_trend_by3_py", "Medical Expense Trend (BY3 → PY)", "pct_ratio", False, "by3",
     "Medical expense"),
    ("per_capita_exp", "Total Per-Capita Expenditure ($ PMPY)", "$pmpy", False, "metric",
     "Medical expense"),
    *[(k, engine.EXPENSE_DEFS[k]["label"], engine.EXPENSE_DEFS[k]["unit"],
       engine.EXPENSE_DEFS[k]["higher_is_better"], "metric", "Spending by setting")
      for k in ORG_EXPENSE_COST],
    *[(k, engine.EXPENSE_DEFS[k]["label"], engine.EXPENSE_DEFS[k]["unit"],
       engine.EXPENSE_DEFS[k]["higher_is_better"], "metric", "Utilization")
      for k in ORG_EXPENSE_UTIL],
    ("quality_score", "Quality Score", "%", True, "metric", "Quality"),
    ("met_qps", "Met Quality Performance Standard", None, None, "qps", "Quality"),
    ("readmits_proxy", "Readmissions (Measure 479)", "%", False, "metric", "Quality"),
    ("cahps_avg", "Patient Experience (CAHPS average)", "measure", True, "metric", "Quality"),
]


def org_years(org: str, optional_on: list[str], cohort: str, vintage_only: bool) -> list[tuple]:
    """(year, profile, member ids) for every year the organization has member ACOs,
    using each year's membership; toggled add-on sets apply in every year."""
    out = []
    for y in sorted(engine.YEARS):
        g = engine.org_members(y, private_orgs()).get(org)
        if not g:
            continue
        acos = list(g["acos"])
        for label in optional_on:
            acos += [a for a in g["optional"].get(label, []) if a not in acos]
        out.append((y, cached_org_profile(tuple(acos), y, cohort, vintage_only, ENGINE_SIGNATURE),
                    set(acos)))
    return out


def _org_r(op: dict, key: str) -> dict:
    """An organization metric as a comparison-like dict (value + weighted percentile)."""
    if key == "shared_savings":
        s = op["shared_savings"]
        return {**s, "value": s["total"]}
    if key == "n_acos":
        return {"value": op["n_acos"]}
    if key in op["metrics"]:
        return op["metrics"][key]
    return op.get("expense", {}).get(key, {})


def org_trend_table(years: list[tuple], rows_spec: list | None = None) -> str:
    two = len(years) >= 2
    head = '<tr><th class="txt">Metric</th>'
    prev_ids = None
    for y, op, ids in years:
        moved = ""
        if prev_ids is not None and ids != prev_ids:
            joined, left = len(ids - prev_ids), len(prev_ids - ids)
            moved = (f' <span title="{joined} ACOs joined and {left} left since the year '
                     f'before">🔄</span>')
        head += (f'<th>PY{y}{moved}<br><span style="font-weight:400">{op["n_acos"]} ACOs'
                 f'</span></th>')
        prev_ids = ids
    if two:
        head += f'<th>Change vs PY{years[-2][0]}</th>'
    head += "</tr>"

    by3 = {}
    for (y0, op0, _i0), (y1, op1, _i1) in zip(years, years[1:]):
        before = {m["aco_id"]: m["by3_year"] for m in op0["members"]}
        by3[y1] = sum(1 for m in op1["members"]
                      if m["aco_id"] in before and before[m["aco_id"]] != m["by3_year"])

    rows, section = [], None
    for key, label, unit, hib, kind, sec in (rows_spec or ORG_TREND_ROWS):
        if sec != section:
            section = sec
            title = {"Risk": "Risk (since BY3; each member against same-vintage peers)",
                     "Medical expense": "Medical expense",
                     "Spending by setting": "Medical expense — spending by setting ($ PMPY)",
                     "Utilization": "Medical expense — utilization"}.get(sec, sec)
            rows.append(f'<tr class="sec"><td colspan="{len(years) + 2}">{title}</td></tr>')
        desc = ("Totals for the organization that year." if kind == "count"
                else engine.ALL_DEFS.get(key, {}).get("description", "")
                if key not in ("shared_savings", "met_qps", "cahps_avg") else MY_DESC.get(key, ""))
        tags = ["lower is better"] if hib is False else []
        cells = []
        for y, op, _ids in years:
            r = _org_r(op, key)
            if kind == "count":
                cells.append(f'<td class="yr"><div class="yr-v">{fmt(r.get("value"), "lives")}</div></td>')
                continue
            if kind == "qps":
                ok = op["met_qps"] == op["n_acos"]
                cells.append(f'<td class="yr"><div class="yr-v">{op["met_qps"]} of {op["n_acos"]}</div>'
                             f'<span class="k-word t-{"good" if ok else "bad"}">'
                             f'{"All met" if ok else "Some missed"}</span></td>')
                continue
            text = fmt_money_short(r.get("value")) if kind == "savings" else fmt(r.get("value"), unit)
            tag = (f"🔄 BY3 reset for {by3[y]} member{'s' if by3[y] != 1 else ''}"
                   if kind == "by3" and by3.get(y) else "")
            p = r.get("performance_pct")
            pill = (rating(p)[1] if p is not None else
                    f'<span class="k-word t-neut">{"Not published" if r.get("value") is None and key == "final_adj" else "No data"}</span>')
            tip = "\n".join([ORG_WEIGHT_NOTE] + (pm_lines(r) if kind == "savings" else []))
            tag_html = f'<div class="yr-tag">{html.escape(tag)}</div>' if tag else ""
            cells.append(f'<td class="yr" title="{html.escape(tip)}"><div class="yr-v">{text}</div>'
                         f'{pill}{tag_html}</td>')
        change = ""
        if two:
            (_y0, op0, _), (_y1, op1, _) = years[-2], years[-1]
            a, b = _org_r(op0, key), _org_r(op1, key)
            if kind == "count":
                d = (b.get("value") or 0) - (a.get("value") or 0)
                change = f'<td class="chg"><span class="chg-n">{"+" if d >= 0 else "-"}{abs(d):,.0f}</span></td>'
            elif kind == "qps":
                change = (f'<td class="chg"><span class="chg-n">{op0["met_qps"]} of {op0["n_acos"]} → '
                          f'{op1["met_qps"]} of {op1["n_acos"]}</span></td>')
            else:
                change = my_change_cell(key if kind == "savings" else key, unit, a, b)
        rows.append(f"<tr>{name_cell(label, tags, desc)}{''.join(cells)}{change}</tr>")
    return (f'<div class="swipe">Swipe the table sideways to see every year →</div>'
            f'<div class="mywrap"><table class="bm my"><thead>{head}</thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>').replace("$", "&#36;")


def org_trend_takeaway(org: str, years: list[tuple]) -> str:
    o = html.escape(org)
    (y0, op0, _), (y1, op1, _) = years[0], years[-1]
    a, b = op0["metrics"]["savings_rate"], op1["metrics"]["savings_rate"]

    def sr(m):
        p = m.get("performance_pct")
        return fmt(m.get("value"), "%") + (f" ({perf_word(p).lower()}, {better(p)})" if p is not None else "")
    moved = (None if a.get("performance_pct") is None or b.get("performance_pct") is None
             else round(b["performance_pct"]) - round(a["performance_pct"]))
    tone = ("neut" if moved is None else "good" if moved >= MY_MIN_MOVE
            else "bad" if moved <= -MY_MIN_MOVE else "mid")
    s1 = (f"<b>{o}'s weighted savings rate went from {sr(a)} in PY{y0} to {sr(b)} in PY{y1}</b>, "
          f"while it went from {op0['n_acos']} to {op1['n_acos']} member ACOs "
          f"({op0['n_beneficiaries']:,.0f} to {op1['n_beneficiaries']:,.0f} beneficiaries).")
    s2 = (f"Shared savings went from {fmt_money_short(op0['shared_savings']['total'])} to "
          f"{fmt_money_short(op1['shared_savings']['total'])}"
          + (f" ({fmt(op0['shared_savings']['pmpm'], '$')} to "
             f"{fmt(op1['shared_savings']['pmpm'], '$')} PMPM)."
             if op0['shared_savings'].get('pmpm') is not None
             and op1['shared_savings'].get('pmpm') is not None else "."))
    return f'<div class="takeaway t-{tone}">{s1} {s2}</div>'.replace("$", "&#36;")



# ---------------------------------------------------------------- trend charts (both views)
# Rows of small multiples: membership and dollars first, then the six headline trends.
TREND_LAYOUT = [["n_beneficiaries", "shared_total"],
                ["savings_rate", "shared_savings", "quality_score"],
                ["expense_trend_by3_py", "risk_ratio_by3_py", "reg_adj"]]
TREND_TITLES = {"n_beneficiaries": "Assigned Beneficiaries",
                "shared_total": "Shared Savings / Losses ($ total)",
                "savings_rate": "Savings Rate (%)",
                "shared_savings": "Shared Savings / Losses ($ PMPY)",
                "quality_score": "Quality Score (%)",
                "expense_trend_by3_py": "Medical Expense Trend (BY3 → PY)",
                "risk_ratio_by3_py": "Risk Score Ratio (BY3 → PY)",
                "reg_adj": "Regional Adjustment ($ PMPY)"}
TREND_UNITS = {"n_beneficiaries": "lives", "shared_total": "$total", "savings_rate": "%",
               "shared_savings": "$pmpy", "quality_score": "%",
               "expense_trend_by3_py": "pct_ratio", "risk_ratio_by3_py": "pct_ratio",
               "reg_adj": "$pmpy"}
TIER_SCALE = (["good", "mid", "bad", "neut"], ["#15803d", "#d97706", "#dc2626", "#64748b"])


def _trend_record(key: str, year: int, value, r: dict | None, group: str = "",
                  seg: str = "0") -> dict | None:
    """One chart point; peer median / middle 50% come along when the comparison has them."""
    if value is None:
        return None
    unit = TREND_UNITS[key]
    scale = 100 if unit == "pct_ratio" else 1
    r = r or {}
    p = r.get("performance_pct")

    def sc(v):
        return None if v is None else v * scale
    return {"metric": key, "year": str(year), "seg": seg, "value": value * scale,
            "median": sc(r.get("cohort_p50")), "p25": sc(r.get("cohort_p25")),
            "p75": sc(r.get("cohort_p75")), "tier": perf_tier(p),
            "plabel": beats(p) if p is not None else "",
            "rating": f"{perf_word(p)} · {beats(p)} of peers" if p is not None else "No rating",
            "group": group, "pmpm": pmpm(value) if unit == "$pmpy" else ""}


def trend_charts(recs: list[dict], who: str):
    """Draw TREND_LAYOUT from records; points colored by rating and labeled 'beats N%'."""
    import altair as alt
    recs = [r for r in recs if r]
    if not recs:
        return
    df = pd.DataFrame(recs)
    tiers = alt.Scale(domain=TIER_SCALE[0], range=TIER_SCALE[1])
    for row in TREND_LAYOUT:
        cols = st.columns(3)
        for i, key in enumerate(row):
            d = df[df["metric"] == key]
            if d.empty:
                continue
            unit = TREND_UNITS[key]
            num = "$,.0f" if unit in ("$pmpy", "$total") else ",.0f" if unit == "lives" else ",.2f"
            axis_fmt = "$~s" if unit == "$total" else "~s" if unit == "lives" else None
            y_title = {"%": "%", "pct_ratio": "% of BY3", "$pmpy": "$ PMPY", "$total": "$",
                       "lives": "Beneficiaries"}[unit]
            tip = [alt.Tooltip("year:N", title="Year"),
                   alt.Tooltip("value:Q", title=who, format=num)]
            if unit == "$pmpy":
                tip.append(alt.Tooltip("pmpm:N", title="PMPM"))
            band_ok = d["p25"].notna().any() and d["p75"].notna().any()
            if band_ok:
                tip += [alt.Tooltip("median:Q", title="Peer median", format=num),
                        alt.Tooltip("p25:Q", title="Peer p25", format=num),
                        alt.Tooltip("p75:Q", title="Peer p75", format=num)]
            tip.append(alt.Tooltip("rating:N", title="Rating"))
            if d["group"].astype(bool).any():
                tip.append(alt.Tooltip("group:N", title="Peer group"))
            base = alt.Chart(d).encode(x=alt.X("year:O", title=None, axis=alt.Axis(
                labelAngle=0, labelExpr="'PY' + datum.label")))
            yaxis = alt.Axis(format=axis_fmt) if axis_fmt else alt.Axis()
            yenc = alt.Y("value:Q", title=y_title, axis=yaxis,
                         scale=alt.Scale(zero=False, padding=16))
            layers = []
            if band_ok:
                layers += [base.mark_area(opacity=0.16, color="#8a94a3").encode(
                               y=alt.Y("p25:Q", title=y_title, axis=yaxis,
                                       scale=alt.Scale(zero=False, padding=16)), y2="p75:Q"),
                           base.mark_line(strokeDash=[4, 3], strokeWidth=2,
                                          color="#8a94a3").encode(y="median:Q")]
            layers += [base.mark_line(strokeWidth=2, color="#2f86e8").encode(y=yenc, detail="seg:N"),
                       base.mark_circle(size=130, opacity=1, stroke="white", strokeWidth=2).encode(
                           y=yenc, color=alt.Color("tier:N", scale=tiers, legend=None),
                           tooltip=tip),
                       base.mark_text(dy=-15, fontSize=11, fontWeight="bold",
                                      color="#64748b").encode(y=yenc, text="plabel:N"),
                       base.mark_circle(size=600, opacity=0).encode(y=yenc, tooltip=tip)]
            with cols[i]:
                st.altair_chart(alt.layer(*layers).properties(title=TREND_TITLES[key], height=190),
                                width="stretch", theme="streamlit")


def multi_year_charts(years: list[dict]):
    """Single ACO: each year against that year's peers (band = peer middle 50%)."""
    recs = []
    for y in years:
        g = group_label(y["cohort"], y["group"])
        s = y.get("shared_savings") or {}
        for key in [k for row in TREND_LAYOUT for k in row]:
            if key == "shared_total":
                recs.append(_trend_record(key, y["year"], s.get("total"),
                                          {"performance_pct": s.get("performance_pct")}, g))
            elif key == "shared_savings":
                recs.append(_trend_record(key, y["year"], s.get("pmpy"), s, g))
            else:
                r = y["metrics"].get(key) or {}
                seg = str(y["by3_year"]) if key in ("risk_ratio_by3_py", "expense_trend_by3_py") else "0"
                recs.append(_trend_record(key, y["year"], r.get("value"), r, g, seg))
    trend_charts(recs, "This ACO")


def org_trend_charts(years: list[tuple]):
    """Organization: weighted values, each point colored by the weighted rating."""
    recs = []
    for y, op, _ids in years:
        s = op["shared_savings"]
        for key in [k for row in TREND_LAYOUT for k in row]:
            if key == "shared_total":
                recs.append(_trend_record(key, y, s.get("total"), {"performance_pct": s.get("performance_pct")}))
            elif key == "shared_savings":
                recs.append(_trend_record(key, y, s.get("pmpy"), {"performance_pct": s.get("performance_pct")}))
            elif key == "n_beneficiaries":
                recs.append(_trend_record(key, y, op["n_beneficiaries"], None))
            else:
                r = op["metrics"].get(key) or {}
                recs.append(_trend_record(key, y, r.get("value"),
                                          {"performance_pct": r.get("performance_pct")}))
    trend_charts(recs, "Organization (weighted)")


def org_options(py: int) -> tuple[dict, list[str], dict[str, float]]:
    """(groups, organizations largest first, total beneficiaries per organization)."""
    groups = engine.org_members(py, private_orgs())
    lives = {o: sum(engine._num((engine.get_aco(a, py) or {}).get("N_AB")) or 0
                    for a in g["acos"]) for o, g in groups.items()}
    orgs = sorted((o for o, g in groups.items() if len(g["acos"]) >= 2 or g["private"]),
                  key=lambda o: -lives[o])
    return groups, orgs, lives


ORG_BASIS = {"name": "ACO name", "override": "Manual override"}


def org_roster(py: int) -> pd.DataFrame:
    """Every grouped ACO with its organization, name, region and how it was grouped."""
    groups, orgs, lives = org_options(py)
    pmap, states = engine.parent_org_map(), engine.aco_states(py)
    rows = []

    def add(org: str, aid: str, basis: str, optional: bool = False):
        row = engine.get_aco(aid, py) or {}
        rows.append({"Parent organization": org, "_optional": optional,
                     "Organization beneficiaries": lives[org],
                     "ACO ID": aid, "ACO name": row.get("ACO_Name"),
                     "Region (service-area states)": ", ".join(states.get(aid, [])),
                     "Beneficiaries": engine._num(row.get("N_AB")),
                     "Grouped by": basis})
    for org in orgs:
        g = groups[org]
        for aid in g["acos"]:
            b = pmap.get(aid, {}).get("basis", "")
            basis = ("Private list" if g["private"] else
                     ORG_BASIS.get(b, "Contact domain " + b.removeprefix("domain ").strip()))
            add(org, aid, basis)
        for label, extra in g["optional"].items():
            for aid in extra:
                add(org, aid, f"Optional: {label} (toggle)", optional=True)
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    # Members largest first, then any optional add-ons, organizations largest first.
    return (df.sort_values(["Organization beneficiaries", "Parent organization", "_optional",
                            "Beneficiaries"], ascending=[False, True, True, False])
              .drop(columns=["Organization beneficiaries", "_optional"]))


@st.cache_data(show_spinner="Rolling up member ACOs…", max_entries=64)
def cached_org_profile(acos: tuple, py: int, cohort: str, vintage_only: bool,
                       signature: str) -> dict:
    """`signature` ties cached results to the engine and data they were computed with."""
    return engine.parent_org_profile(list(acos), py, cohort, vintage_only)


# ---------------------------------------------------------------- header
st.title("ACO Benchmark")
_meta = engine.meta()
vint = _meta.get("data_vintage", "")
build = _meta.get("build_id", "unknown")
st.caption(f"Medicare Shared Savings Program performance and quality benchmarking · {vint} · "
           "public CMS data only")
# Deployment tell-tale: if this timestamp is older than your last data build,
# the running instance is serving stale data files.
st.caption(f"Data build: {build}")

FIN_ORDER = ["savings_rate", "risk_ratio_by3_py", "expense_trend_by3_py", "final_adj",
             "n_beneficiaries", "quality_score", "per_capita_exp", "benchmark_per_capita",
             "share_rate", "admits_per_1000", "ed_visits_per_1000", "pc_services_per_1000",
             "readmits_proxy", "snf_admits_per_1000", "snf_los", "hcc_risk_py",
             "reg_adj", "prior_sav_adj", "pop_adj", "pct_dual", "pct_lti"]

# ---------------------------------------------------------------- view + selection
VIEWS = ["Single ACO", "Parent organization"]
st.session_state.setdefault("view_choice", VIEWS[0])


def _set_view(v: str):
    st.session_state["view_choice"] = v


st.markdown('<div class="step">① Choose a view</div>', unsafe_allow_html=True)
v1, v2 = st.columns(2)
for col, v, key, label in (
        (v1, VIEWS[0], "view_aco",
         "🔎 **Single ACO** · one ACO's results against its peers"),
        (v2, VIEWS[1], "view_org",
         "🏢 **Parent Organization** · every ACO run by one company or health system, rolled up")):
    with col:
        st.button(label, key=key, width="stretch", on_click=_set_view, args=(v,),
                  type="primary" if st.session_state["view_choice"] == v else "secondary")
view = st.session_state["view_choice"]
ORG_VIEW = view == VIEWS[1]

if not ORG_VIEW:
    st.markdown('<div class="step">② Pick an ACO and performance year</div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns([3, 1])
    with c2:
        py = st.selectbox("Performance year", engine.YEARS, key="py")
    with c1:
        names = {a["aco_id"]: f'{a["aco_name"]} · {a["aco_id"]} · {int(a["n_beneficiaries"] or 0):,} lives'
                 for a in engine.list_acos(py)}
        aco_id = st.selectbox("ACO", list(names), format_func=names.get, index=None,
                              placeholder="Start typing an ACO name or ID…",
                              **sticky("sel", list(names)))
    st.markdown('<div class="step">③ Choose who to compare against</div>', unsafe_allow_html=True)
    focus, vintage_only = cohort_radio(aco_id, py)
    st.divider()

    if aco_id:
        rep = engine.benchmark_aco(aco_id, performance_year=py, vintage_only=vintage_only)
        a = rep["aco"]
        fl = flags_by_key(a.get("quality_flags"))
        st.markdown(f"### {a['aco_name']}")
        bits = [f"**Track:** {a['track']}", f"**Revenue:** {a['rev_cat']}",
                f"**Size:** {a['size_band']}", f"**Risk:** {a['risk_model']}"]
        if a["n_beneficiaries"]:
            bits.append(f"**Beneficiaries:** {int(a['n_beneficiaries']):,}")
        if a.get("by3_vintage"):
            gap = py - int(a["by3_year"])
            bits.append(f"**BY3:** {int(a['by3_year'])} ({gap} year{'s' if gap != 1 else ''} "
                        f"before PY{py})")
        if a["service_area"]:
            bits.append(f"**Service area:** {', '.join(a['service_area'])}")
        if a["regional_peer_n"]:
            bits.append(f"**Regional peers:** {a['regional_peer_n']}")
        st.markdown(" · ".join(bits))
        notes = []
        if a.get("final_adj_type") and a["final_adj_type"] != "Not published":
            notes.append(f"CMS applied: {a['final_adj_type']}")
        flex_note = pc_flex_text(a.get("pc_flex"))
        if (a.get("pc_flex") or {}).get("adjustment"):
            flex_note += " (not counted in the Shared Savings ranking, so every ACO is ranked alike)"
        notes.append(f"PC Flex settlement adjustment: {flex_note}")
        st.caption(no_math(" · ".join(notes)))
        # An ACO with no regional peers falls back to all ACOs, as the tables do.
        pick = focus if focus in rep["metrics"]["savings_rate"]["comparisons"] else "all"
        st.markdown(headline_boxes(rep, pick, engine.shared_savings(aco_id, py, pick, vintage_only)),
                    unsafe_allow_html=True)
    else:
        st.info("Pick an ACO above to see its performance.")
else:
    aco_id = None
    st.markdown('<div class="step">② Pick a parent organization and performance year</div>',
                unsafe_allow_html=True)
    c1, c2 = st.columns([3, 1])
    with c2:
        py = st.selectbox("Performance year", engine.YEARS, key="py")
    groups, orgs, org_lives = org_options(py)
    org, acos = None, []
    with c1:
        if not orgs:
            st.info(f"No parent organizations with two or more ACOs in PY{py}.")
        else:
            # Open the parent of the ACO last viewed in the Single ACO view.
            last_aco = st.session_state.get("_sel")
            mine = next((o for o in orgs if last_aco in groups[o]["acos"]), None)
            if last_aco != st.session_state.get("_org_for_aco"):
                st.session_state["_org_for_aco"] = last_aco
                if mine:
                    st.session_state["org"] = st.session_state["_org"] = mine
            if st.session_state.get("org_sort") == "Name":
                orgs = sorted(orgs, key=str.casefold)
            org = st.selectbox(
                "Parent organization", orgs,
                # Dropdown options are plain text, so organizations from the private settings
                # (e.g. the user's own) stand out with a star and capitals instead of bold.
                format_func=lambda o: (f'{"⭐ " + o.upper() if groups[o]["private"] else o} · '
                                       f'{len(groups[o]["acos"])} ACOs · '
                                       f'{org_lives[o]:,.0f} beneficiaries'),
                **sticky("org", orgs, default=mine or orgs[0]))
    if org:
        st.radio("Sort organizations by", ["Beneficiaries", "Name"], horizontal=True,
                 key="org_sort")
        g = groups[org]
        acos = list(g["acos"])
        for label, extra in g["optional"].items():
            if st.toggle(f"Include {label} ({', '.join(extra)})", key=f"org_opt_{label}",
                         value=False):
                acos += [a_ for a_ in extra if a_ not in acos]
    st.markdown('<div class="step">③ Choose who to compare each member against</div>',
                unsafe_allow_html=True)
    focus, vintage_only = org_cohort_radio()
    st.divider()

if ORG_VIEW:
    _t = st.tabs(["🔎 ACO Performance", "📈 Multi-Year Trends", "📖 Methodology"])
    TAB = {"org": _t[0], "org_trends": _t[1], "method": _t[2]}
else:
    _t = st.tabs(["🔎 ACO Performance", "🩺 Quality Performance",
                  "💵 Medical Expense Performance", "📈 Multi-Year Trends", "📖 Methodology"])
    TAB = {"perf": _t[0], "quality": _t[1], "medex": _t[2], "multi": _t[3], "method": _t[4]}

if not ORG_VIEW:
    # ================================================================ TAB 1
    with TAB["perf"]:
        if aco_id:
            st.markdown(performance_takeaway(rep, pick, engine.shared_savings(aco_id, py, pick, vintage_only),
                                             fl, a["aco_name"], py), unsafe_allow_html=True)
            st.markdown(aco_drivers(rep, pick, engine.shared_savings(aco_id, py, pick, vintage_only),
                                    aco_id, py), unsafe_allow_html=True)
            st.markdown("#### Financial benchmark")
            qps = fl.get("Met_QPS", {}).get("state")
            st.markdown(benchmark_table(rep, FIN_ORDER, focus, engine.cohort_sizes(aco_id, py), qps),
                        unsafe_allow_html=True)
            st.markdown(TABLE_LEGEND, unsafe_allow_html=True)
            st.write("")

            with st.expander("Quality determination flags — what drove the sharing rate"):
                st.dataframe(pd.DataFrame([{
                    "Flag": f["label"], "Value": f["state"],
                    "Confidence": f["confidence"], "Meaning": f["description"],
                } for f in a.get("quality_flags", []) if published(f)]), hide_index=True, width='stretch')

            st.markdown("#### Narrative")
            uq = st.text_input("Optional — focus the narrative on a question",
                               placeholder="e.g. Is our risk score growth defensible?")
            if st.button("Generate narrative", type="primary"):
                if not os.environ.get("ANTHROPIC_API_KEY"):
                    st.error("Set ANTHROPIC_API_KEY to enable narrative generation.")
                else:
                    focused = engine.focus_report(rep, focus)
                    slim = {"aco": focused["aco"], "performance_year": focused["performance_year"],
                            "focus_cohort": focus,
                            "metrics": {k: {kk: vv for kk, vv in m.items() if kk != "source_col"}
                                        for k, m in focused["metrics"].items()}}
                    prompt = load_prompt("narrative.md").format(
                        aco_name=a["aco_name"],
                        focus_note=(f"The reader selected **{COHORT_LABELS.get(focus, focus)}** as the "
                                    f"comparison cohort. Anchor the analysis there."
                                    + (" The reader also chose to compare every metric against "
                                       f"same-vintage ACOs only ({a['by3_vintage']})."
                                       if vintage_only else "")),
                        payload=json.dumps(slim, default=str)[:60000],
                        user_question=(f"The reader specifically asks: {uq}" if uq else ""))
                    with st.spinner("Generating…"):
                        try:
                            st.write(claude(prompt))
                        except Exception as e:
                            st.error(f"Narrative failed: {e}")

    # ================================================================ TAB 2
    with TAB["quality"]:
        st.markdown("### Quality performance")
        st.caption("Every reported quality measure ranked against a peer cohort, "
                   "direction-adjusted so a high percentile always means good performance.")
        if aco_id:
            qp = engine.quality_profile(aco_id, cohort=focus, performance_year=py,
                                        vintage_only=vintage_only)
            if not qp:
                st.warning("No quality data for this ACO.")
            else:
                c = qp["cohort"]
                qfl = flags_by_key(qp["aco"].get("quality_flags"))
                # The gates matter more to the economics than the score does.
                st.markdown(quality_boxes(rep, pick, qfl), unsafe_allow_html=True)
                qs = rep["metrics"]["quality_score"]
                qs_c = qs["comparisons"].get(pick)
                st.markdown(quality_takeaway(
                    a["aco_name"], py, qfl, {**qs_c, "value": qs["value"]} if qs_c else {},
                    group_label(pick, qs_c["cohort_value"]) if qs_c else "its peers",
                    qp["domain_summary"]), unsafe_allow_html=True)
                m2, m3, m4 = st.columns(3)
                m2.metric("Measures reported", len(qp["measures"]))
                m3.metric("Below cohort median", len([x for x in qp["measures"]
                                                      if x["performance_pct"] < 50]))
                m4.metric("Peer cohort size", c["n_peers"])
                if c["small_sample"]:
                    st.markdown('<div class="warnbox">Small peer cohort — treat these '
                                'comparisons as directional.</div>', unsafe_allow_html=True)

                title, subtitle = cohort_header(c)
                group = cohort_text(c)

                def measure_rows(items: list[dict]) -> list[str]:
                    return [table_row(
                        name_cell(mm["label"],
                                  ["lower is better"] if mm["higher_is_better"] is False else [],
                                  mm["description"]),
                        fmt(mm["value"], "measure"),
                        pct_cell(mm, "measure", measure_group(mm, group))) for mm in items]

                g1, g2 = st.columns(2)
                with g1:
                    st.markdown("##### Biggest gaps")
                    st.markdown(rank_table(title, subtitle, measure_rows(qp["biggest_gaps"]),
                                           "Measure", compact=True), unsafe_allow_html=True)
                with g2:
                    st.markdown("##### Strongest measures")
                    st.markdown(rank_table(title, subtitle, measure_rows(qp["top_strengths"]),
                                           "Measure", compact=True), unsafe_allow_html=True)

                st.markdown("##### Performance by domain")
                st.markdown(rank_table(title, subtitle, [table_row(
                    name_cell(d["domain"]), str(d["n_measures"]),
                    f'<td class="pct" title="Average percentile of {d["n_measures"]} measures">'
                    f'<div class="rate">{"".join(rating(d["avg_performance_pct"]))}</div></td>')
                    for d in qp["domain_summary"]],
                    "Domain", "Measures"), unsafe_allow_html=True)

                st.markdown("##### Quality determination")
                st.caption("Laid out like Tables 1–2 of CMS's Quality Performance Report. "
                           "Hover a row for what it means.")
                st.markdown(determination_table(fmt(qs["value"], "%"), qfl, py), unsafe_allow_html=True)
                if published(qfl.get("Report_CQM")) and qfl.get("Report_CQM"):
                    st.caption("† Caveat: CMS's PY2025 data dictionary doesn't define this flag (the "
                               "file calls it \"CQM\"). \"MIPS CQM\" is inferred from the eCQM and "
                               "Medicare CQM flags beside it.")

                measures = [mm for mm in qp["measures"] if not mm["measure_id"].startswith("CAHPS")]
                cahps = [mm for mm in qp["measures"] if mm["measure_id"].startswith("CAHPS")]
                st.markdown("##### Measure results")
                st.caption("Laid out like CMS Table 3. SSP ACO mean is the average rate of every ACO "
                           "reporting the measure this year. Measures 001, 112, 134 and 236 can be reported "
                           "several ways that aren't comparable, so their mean and rating use only ACOs "
                           "that reported the same way. Outcome measures are the ones the alternative "
                           "quality standard is judged on.")
                st.markdown(measure_table(measures, title, subtitle, group, with_collection=True),
                            unsafe_allow_html=True)
                caveats = ["Only measures still in CMS's PY2025 file are shown, in every year; "
                           "Measure 484 and the Web Interface-only measures (318, 110, 226, 113, "
                           "438, 370) are left out."]
                if py >= 2025:
                    caveats += ["CMS retired the Web Interface for PY2025, and most ACOs used it "
                                "before, so most measure rates aren't comparable with PY2024 or "
                                "earlier.",
                                "Breast cancer screening (112) covers women 40–74 in CMS's PY2025 "
                                "definition, up from 50–74."]
                else:
                    caveats += ["Most ACOs reported through the CMS Web Interface this year; CMS "
                                "retired it for PY2025, so these rates aren't directly comparable "
                                "with PY2025."]
                st.caption("Caveats: " + " ".join(caveats))
                if cahps:
                    st.markdown("##### CAHPS for MIPS survey")
                    st.caption("Laid out like CMS Table 5: patient-experience summary survey measures.")
                    st.markdown(measure_table(cahps, title, subtitle, group, with_collection=False),
                                unsafe_allow_html=True)
                    if py >= 2025:
                        st.caption("Caveat: CMS did not score Health Status / Functional Status "
                                   "(CAHPS-7) for PY2025 because it had no benchmark; it is shown "
                                   "for reference only.")
                st.markdown(TABLE_LEGEND, unsafe_allow_html=True)
                st.caption("Not in the public CMS file, so not shown: numerators and denominators, MIPS "
                           "benchmarks and deciles, data completeness, measure-level detail of the "
                           "eCQM / MIPS CQM incentive (CMS Table 4), and population and income bonus "
                           "points (CMS Tables 6–7).")
                rows = [{
                    "Measure #": mm["measure_id"],
                    "Measure": mm["label"],
                    "Domain": mm["domain"],
                    "Reported via": mm["collection"],
                    "Outcome measure": "Yes" if mm["outcome"] else "No",
                    "Direction": "lower is better" if mm["higher_is_better"] is False else "higher is better",
                    "This ACO": round(mm["value"], 2),
                    "SSP ACO mean": round(mm["aco_mean"], 2),
                    "Cohort p25": round(mm["cohort_p25"], 2),
                    "Median": round(mm["cohort_p50"], 2),
                    "Cohort p75": round(mm["cohort_p75"], 2),
                    "Performance": round(mm["performance_pct"], 1),
                    "n": mm["cohort_n"],
                } for mm in qp["measures"]]
                st.download_button("Download quality detail (CSV)",
                                   pd.DataFrame(rows).to_csv(index=False),
                                   file_name=f"quality_{aco_id}_{py}.csv", mime="text/csv")

                st.markdown("##### Quality coaching narrative")
                quq = st.text_input("Optional — focus the narrative on a question",
                                    placeholder="e.g. What are the two cheapest measures to move "
                                                "us above the quality gate?", key="qual_q")
                if st.button("Generate quality narrative", type="primary"):
                    if not os.environ.get("ANTHROPIC_API_KEY"):
                        st.error("Set ANTHROPIC_API_KEY to enable narrative generation.")
                    else:
                        prompt = load_prompt("quality_coach.md").format(
                            aco_name=qp["aco"]["aco_name"],
                            cohort_label=cohort_text(c),
                            cohort_n=c["n_peers"],
                            payload=json.dumps({"composite_quality_score": qp["aco"]["quality_score"],
                                                "quality_flags": qp["aco"].get("quality_flags"),
                                                "domain_summary": qp["domain_summary"],
                                                "measures": qp["measures"]}, default=str)[:60000],
                            user_question=(f"The reader specifically asks: {quq}" if quq else ""))
                        with st.spinner("Generating…"):
                            try:
                                st.markdown(claude(prompt))
                            except Exception as e:
                                st.error(f"Narrative failed: {e}")

    # ================================================================ TAB 3
    with TAB["medex"]:
        st.markdown("### Medical expense performance")
        st.caption("Per-capita cost and utilization ranked against a peer cohort. Spend and acute "
                   "use rank lower-is-better; primary-care contact ranks higher-is-better, since "
                   "raising it is often how acute utilization comes down.")
        if aco_id:
            ep = engine.expense_profile(aco_id, cohort=focus, performance_year=py,
                                        vintage_only=vintage_only)
            if not ep:
                st.warning("No expense data for this ACO.")
            else:
                c = ep["cohort"]
                a = ep["aco"]
                title, subtitle = cohort_header(c)
                group = cohort_text(c)
                st.markdown(expense_boxes(rep, pick), unsafe_allow_html=True)
                st.markdown(expense_takeaway(rep, pick, ep, a["aco_name"], py), unsafe_allow_html=True)
                if c["small_sample"]:
                    st.markdown('<div class="warnbox">Small peer cohort — treat these '
                                'comparisons as directional.</div>', unsafe_allow_html=True)

                def expense_rows(items: list[dict]) -> list[str]:
                    return [table_row(name_cell(mm["label"], title=mm["description"]),
                                      fmt(mm["value"], mm["unit"]),
                                      pct_cell(mm, mm["unit"], group))
                            for mm in items]

                g1, g2 = st.columns(2)
                with g1:
                    st.markdown("##### Biggest gaps")
                    st.markdown(rank_table(title, subtitle, expense_rows(ep["biggest_gaps"]),
                                           compact=True), unsafe_allow_html=True)
                with g2:
                    st.markdown("##### Strongest areas")
                    st.markdown(rank_table(title, subtitle, expense_rows(ep["top_strengths"]),
                                           compact=True), unsafe_allow_html=True)

                for family, items in (("Cost", ep["cost"]), ("Utilization", ep["utilization"])):
                    st.markdown(f"##### {family}")
                    st.markdown(rank_table(title, subtitle, expense_rows(items)),
                                unsafe_allow_html=True)
                st.markdown(TABLE_LEGEND, unsafe_allow_html=True)

                all_rows = pd.DataFrame([{
                    "Family": mm["family"], "Metric": mm["label"], "Unit": mm["unit"],
                    "This ACO": mm["value"], "Cohort p25": mm.get("cohort_p25"),
                    "Median": mm.get("cohort_p50"), "Cohort p75": mm.get("cohort_p75"),
                    "Performance percentile": mm["performance_pct"], "n": mm["cohort_n"],
                } for mm in ep["cost"] + ep["utilization"]])
                st.download_button("Download expense detail (CSV)", all_rows.to_csv(index=False),
                                   file_name=f"expense_{aco_id}_{py}.csv", mime="text/csv")

                st.markdown("##### Medical expense narrative")
                expq = st.text_input("Optional — focus the narrative on a question",
                                     placeholder="e.g. Where is our post-acute spend leaking, and "
                                                 "is it a SNF admission or a length-of-stay problem?",
                                     key="exp_q")
                if st.button("Generate expense narrative", type="primary"):
                    if not os.environ.get("ANTHROPIC_API_KEY"):
                        st.error("Set ANTHROPIC_API_KEY to enable narrative generation.")
                    else:
                        prompt = load_prompt("medical_expense.md").format(
                            aco_name=a["aco_name"],
                            cohort_label=cohort_text(c),
                            cohort_n=c["n_peers"],
                            payload=json.dumps({
                                "total_per_capita_expenditure": a["per_capita_exp"],
                                "by3_vintage": a["by3_vintage"],
                                "by3_anchored_metrics": ep["by3_metrics"],
                                "n_beneficiaries": a["n_beneficiaries"],
                                "cost": ep["cost"],
                                "utilization": ep["utilization"],
                            }, default=str)[:60000],
                            user_question=(f"The reader specifically asks: {expq}" if expq else ""))
                        with st.spinner("Generating…"):
                            try:
                                st.markdown(claude(prompt))
                            except Exception as e:
                                st.error(f"Narrative failed: {e}")

    # ================================================================ TAB 4 (multi-year)
    with TAB["multi"]:
        st.markdown("### Multi-year trends")
        st.caption("Every performance year this ACO appears in. Each year is ranked against the "
                   "ACO's own group that year (its track, service area, revenue category or size "
                   "that year), so percentiles compare fairly even when values don't.")
        if aco_id:
            years = engine.multi_year_profile(aco_id, cohort=focus, vintage_only=vintage_only)
            st.markdown(multi_year_takeaway(years, focus, a["aco_name"]), unsafe_allow_html=True)
            st.markdown("##### Key metrics by year")
            st.markdown(multi_year_table(years, focus), unsafe_allow_html=True)
            st.markdown(TABLE_LEGEND, unsafe_allow_html=True)
            st.caption("Change compares the latest year with the one before. Its color follows the "
                       "move in percentile (green = moved up against peers), and the gray line beneath "
                       "is the raw change. 🔄 marks a new BY3 base (a new agreement period) or a "
                       "different peer group than the year before. Quality measure rates (001, 112, "
                       "134, 236) are left out: most ACOs changed reporting method when CMS retired "
                       "the Web Interface for PY2025.")

            if len(years) >= 2:
                st.markdown("##### Trends")
                dot = ('<i style="width:10px;height:10px;border-radius:50%;margin:0 2px 0 {m}px;'
                       'background:{c}"></i>')
                st.markdown('<div class="my-key"><i style="width:22px;height:3px;background:#2f86e8">'
                            '</i>This ACO<i style="width:22px;border-top:2px dashed #8a94a3"></i>'
                            'Peer median that year<i style="width:22px;height:11px;'
                            'background:rgba(138,148,163,.3)"></i>Middle 50% of peers that year</div>'
                            '<div class="my-key">Dots show the rating against that year\'s peers, '
                            'labeled with the share of peers it beats:'
                            + dot.format(m=12, c="#15803d") + 'Above Average / Excellent'
                            + dot.format(m=12, c="#d97706") + 'Average'
                            + dot.format(m=12, c="#dc2626") + 'Below Average / Poor</div>',
                            unsafe_allow_html=True)
                multi_year_charts(years)
                st.caption("Shared savings is PMPY here so ACO size doesn't drive the "
                           "comparison. BY3 lines break where a new agreement reset the base year.")

            with st.expander("Cost and utilization by year"):
                per_year = []
                for y in years:
                    ep = engine.expense_profile(aco_id, cohort=focus, performance_year=y["year"],
                                                vintage_only=vintage_only)
                    per_year.append((y, {m["key"]: m for m in ep["cost"] + ep["utilization"]}))
                items = [(m["key"], m["label"], m["unit"], m["higher_is_better"])
                         for m in engine.EXPENSE_DEFS.values()]
                st.markdown(my_detail_table(per_year, items, focus), unsafe_allow_html=True)

            with st.expander("Patient experience (CAHPS) by year"):
                per_year = []
                for y in years:
                    qp = engine.quality_profile(aco_id, cohort=focus, performance_year=y["year"],
                                                vintage_only=vintage_only)
                    per_year.append((y, {m["key"]: m for m in qp["measures"]}))
                items = [(k, d["label"].removeprefix("CAHPS: "), "measure", d["higher_is_better"])
                         for k, d in engine.QUALITY_DEFS.items() if k.startswith("q_cahps_")]
                st.markdown(my_detail_table(per_year, items, focus), unsafe_allow_html=True)
                st.caption("CAHPS-7 (health status) was not scored by CMS for PY2025.")

            if len(years) >= 2:
                st.markdown("##### Year-over-year commentary")
                myq = st.text_input("Optional — focus the commentary on a question", key="my_q",
                                    placeholder="e.g. What drove the change in our savings rate?")
                if st.button("Generate commentary", type="primary", key="my_go"):
                    if not os.environ.get("ANTHROPIC_API_KEY"):
                        st.error("Set ANTHROPIC_API_KEY to enable narrative generation.")
                    else:
                        payload = [{
                            "performance_year": y["year"],
                            "peer_group": group_label(y["cohort"], y["group"]),
                            "track": y["track"], "by3_year": y["by3_year"],
                            "benchmark_adjustment_type": y["final_adj_type"],
                            "met_quality_standard": y["met_qps"],
                            "met_alternative_standard": y["met_alt_qps"],
                            "pc_flex": y["pc_flex"],
                            "shared_savings": {k: y["shared_savings"].get(k) for k in
                                               ("total", "pmpy", "pmpm", "performance_pct",
                                                "cohort_p50", "cohort_n")},
                            "metrics": {k: {f: m.get(f) for f in
                                            ("value", "performance_pct", "cohort_p50", "cohort_n",
                                             "same_vintage")}
                                        for k, m in y["metrics"].items()},
                        } for y in years]
                        prompt = load_prompt("multi_year.md").format(
                            aco_name=a["aco_name"],
                            payload=json.dumps(payload, default=str),
                            user_question=(f"The reader specifically asks: {myq}" if myq else ""))
                        with st.spinner("Generating…"):
                            try:
                                st.markdown(no_math(claude(prompt)))
                            except Exception as e:
                                st.error(f"Commentary failed: {e}")
        else:
            st.info("Pick an ACO above to see its history.")

if ORG_VIEW:
    # ================================================================ TAB 5 (parent organization)
    with TAB["org"]:
        st.markdown(f"### {html.escape(org) if org else 'Parent organization'}: ACO performance")
        st.caption("ACOs grouped under the company or health system behind them, rolled up and "
                   "weighted by assigned beneficiaries. Uses the performance year, organization "
                   "and Compare against choices above.")
        if not org:
            st.info(f"No parent organizations with two or more ACOs in PY{py}.")
        else:
            op = cached_org_profile(tuple(acos), py, focus, vintage_only, ENGINE_SIGNATURE)

            tracks = " · ".join(f"{track_name(t)}: {n} ACO{'s' if n != 1 else ''}"
                                for t, n in op["tracks"].items())
            st.markdown(f"**{op['n_acos']} ACOs** · **{op['n_beneficiaries']:,.0f}** assigned "
                        f"beneficiaries")
            st.markdown(f"**Tracks:** {tracks}")
            notes = []
            if g["private"]:
                notes.append("Member list from this app's private settings.")
            if g["missing"]:
                notes.append(f"Not in the PY{py} results: {', '.join(g['missing'])}.")
            if notes:
                st.caption(" ".join(notes))
            st.markdown(org_headline_boxes(op), unsafe_allow_html=True)
            st.markdown(org_takeaway(org, op, py), unsafe_allow_html=True)
            st.markdown(org_drivers(op), unsafe_allow_html=True)

            st.markdown("#### Member ACOs")
            st.markdown(org_member_table(op), unsafe_allow_html=True)
            st.caption("Each member is rated against its own peer group for the Compare against "
                       "choice (its track, region, revenue category or size). Hover a cell for that "
                       "group's median and middle 50%.")

            st.markdown("#### Financial benchmark (weighted)")
            st.markdown(org_benchmark_table(op), unsafe_allow_html=True)
            st.markdown(TABLE_LEGEND, unsafe_allow_html=True)
            st.caption(ORG_WEIGHT_NOTE + " Assigned beneficiaries is the organization total. "
                       "Grouping uses ACO names and the contact domain CMS lists for each ACO; "
                       "corrections go in data/parent_org_overrides.csv. The Methodology tab lists "
                       "every organization's ACOs.")

            st.markdown("#### Organization commentary")
            oq = st.text_input("Optional — focus the commentary on a question", key="org_q",
                               placeholder="e.g. Why do some members lag, and what would close the gap?")
            if st.button("Generate commentary", type="primary", key="org_go"):
                if not os.environ.get("ANTHROPIC_API_KEY"):
                    st.error("Set ANTHROPIC_API_KEY to enable narrative generation.")
                else:
                    prompt = load_prompt("parent_org.md").format(
                        org_name=org, cohort_label=COHORT_LABELS.get(focus, focus),
                        payload=org_payload(org, op)[:90000],
                        user_question=(f"The reader specifically asks: {oq}" if oq else ""))
                    with st.spinner("Generating…"):
                        try:
                            st.markdown(no_math(claude(prompt, max_tokens=1500)))
                        except Exception as e:
                            st.error(f"Commentary failed: {e}")

    # ================================================================ TAB (organization trends)
    with TAB["org_trends"]:
        st.markdown(f"### {html.escape(org) if org else 'Parent organization'}: multi-year trends")
        st.caption("Organization-level results by year, weighted by assigned beneficiaries. Uses "
                   "the organization, add-on and Compare against choices above.")
        if not org:
            st.info(f"No parent organizations with two or more ACOs in PY{py}.")
        else:
            optional_on = [lbl for lbl in g["optional"] if st.session_state.get(f"org_opt_{lbl}")]
            oyears = org_years(org, optional_on, focus, vintage_only)
            if len(oyears) < 2:
                st.caption(f"{org} has member ACOs in one performance year only, so there is no "
                           "history yet.")
            else:
                st.markdown(org_trend_takeaway(org, oyears), unsafe_allow_html=True)
                st.markdown(org_trend_table(oyears), unsafe_allow_html=True)
                with st.expander("All medical expense categories by year"):
                    all_rows = [(k, d["label"], d["unit"], d["higher_is_better"], "metric",
                                 "Spending by setting" if d["family"] == "cost" else "Utilization")
                                for k, d in engine.EXPENSE_DEFS.items()]
                    st.markdown(org_trend_table(oyears, all_rows), unsafe_allow_html=True)
                st.caption("Each year uses the ACOs in the organization that year (🔄 marks "
                           "ACOs joining or leaving); add-ons toggled above apply in every year. "
                           "Change compares the latest year with the one before, colored by the "
                           "move in weighted percentile, with the raw change beneath. BY3 ratios "
                           "mix members with different BY3 years, so a member's new agreement "
                           "(🔄 BY3 reset) can move them.")
                st.markdown('<div class="my-key">Dots show the weighted rating that year, '
                            'labeled with the share of peers it beats:<i style="width:10px;height:10px;'
                            'border-radius:50%;margin:0 2px 0 12px;background:#15803d"></i>Above '
                            'Average / Excellent<i style="width:10px;height:10px;border-radius:'
                            '50%;margin:0 2px 0 12px;background:#d97706"></i>Average<i style="'
                            'width:10px;height:10px;border-radius:50%;margin:0 2px 0 12px;'
                            'background:#dc2626"></i>Below Average / Poor</div>',
                            unsafe_allow_html=True)
                org_trend_charts(oyears)

# ================================================================ TAB 6 (methodology)
with TAB["method"]:
    mm = engine.meta()
    st.markdown("### Methodology")
    st.markdown(f"**Data vintage:** {mm.get('data_vintage')}")
    st.markdown("#### Derived KPIs")
    for k in ("risk_ratio_by3_py", "expense_trend_by3_py", "by3_vintage", "quality_cliff",
              "final_adj", "rate_scale", "pc_flex", "quality_coalescing", "inverse_measures",
              "regional_peers"):
        if k in mm["methodology"]:
            st.markdown(f"**`{k}`** — {mm['methodology'][k]}")
    st.markdown("#### Quality determination flags")
    st.dataframe(pd.DataFrame([{
        "Flag": f["label"], "Confidence": f["confidence"], "Meaning": f["description"],
    } for f in mm.get("quality_flags", [])]), hide_index=True, width='stretch')
    st.caption('Flags marked "verify" are readings inferred from the published data '
               "relationships; confirm against the CMS data dictionary before asserting "
               "them to a client.")

    st.markdown("#### Quality measures")
    st.dataframe(pd.DataFrame([{
        "Measure": q["label"], "Domain": q["domain"],
        "Direction": "lower is better" if q["higher_is_better"] is False else "higher is better",
        "PUF fields": ", ".join(q["variants"]),
    } for q in mm["quality_measures"]]), hide_index=True, width='stretch')
    st.markdown(f"#### Parent organizations (PY{py})")
    st.markdown(
        "CMS doesn't publish parent organizations. ACOs are grouped by their name (e.g. "
        "\"Aledade 101 …\") or by the contact email / website domain CMS lists for them in the "
        "ACO Participants file (e.g. Caravan Health's ACOs list cvshealth.com). Private member "
        "lists come from the app's settings, and corrections go in "
        "`data/parent_org_overrides.csv`.\n\n"
        "**How organization ratings work.** Each member ACO is first ranked against its own "
        "peer group, the Compare against choice (its track, region, revenue category or size; "
        "BY3 ratios only against ACOs with the same BY3 year). The organization's percentile is "
        "the average of those member percentiles, weighted by assigned beneficiaries, so "
        "\"beats 77%\" means the typical beneficiary is in a member ACO that does better than "
        "77% of its peers. It is not a "
        "rank among organizations. The value shown beside it is the beneficiary-weighted "
        "average of the members' values.")
    roster = org_roster(py)
    if roster.empty:
        st.caption("No parent organizations this year.")
    else:
        st.dataframe(roster, hide_index=True, width="stretch", column_config={
            "Beneficiaries": st.column_config.NumberColumn(format="%d")})
        st.caption(f"{roster['Parent organization'].nunique()} organizations, "
                   f"{len(roster)} ACOs. Use the column headers to sort; the search icon in the "
                   f"table's toolbar filters.")

    st.markdown("#### Limitations")
    st.markdown("""
- FFS-only. Comparisons exclude Medicare Advantage populations.
- Regional peers are defined by shared service-area **state**, the finest geography
  the ACO Participants file publishes. A multi-state ACO inherits a broad peer set.
- Quality measures reported through different mechanisms (Web Interface, eCQM,
  MIPS CQM, Medicare CQM) are coalesced; scores are not perfectly comparable across
  mechanisms, so each multi-method measure is ranked only within its method. The Web
  Interface was retired for PY2025, so most measure rates are not comparable year to year.
- Regional peers use each year's ACO Participants file; an ACO a year's file doesn't list
  uses the nearest year's.
- Percentile ranks are exact within the cohort, but cohorts under ~25 ACOs carry
  wide uncertainty.
- Public-use file only: ACO-level aggregates, no provider or claims detail.
""")
    st.markdown("#### Sources")
    for k, v in mm["sources"].items():
        st.markdown(f"- {k}: {v}")

st.markdown(f'<div class="src">Sources: CMS Shared Savings Program Public-Use Files and '
            f'ACO Participants file. {vint}. Public data only — no PHI, no claims-level '
            f'data, no proprietary inputs.</div>', unsafe_allow_html=True)
