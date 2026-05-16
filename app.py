"""
V-Tracker — Part B: Infection Data
Tech: Python (Flask) + HTML + CSS only. NO JavaScript.
Charts: matplotlib rendered server-side → base64 PNG embedded in HTML.

Pages:
  1B  /  or /mission              Mission statement
  2B  /infection/burden           Disease burden by income tier
  3B  /infection/above-average    Countries above global rate

SQL criteria all 5 demonstrated (see inline comments).
"""

import sqlite3, io, base64, os, math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from flask import Flask, render_template, request, g

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "immunisation.db")

# ── DB helpers ─────────────────────────────────────────────────────────────────

def get_db():
    db = getattr(g, "_db", None)
    if db is None:
        db = g._db = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_db(e):
    db = getattr(g, "_db", None)
    if db: db.close()

def q(sql, args=()):
    return [dict(r) for r in get_db().execute(sql, args).fetchall()]

def q1(sql, args=()):
    row = get_db().execute(sql, args).fetchone()
    return dict(row) if row else {}

def fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()

def get_infection_types():
    return q("SELECT id, description FROM Infection_Type ORDER BY description")  # SQL 1

def get_economies():
    return q("SELECT economyID, phase FROM Economy ORDER BY economyID")           # SQL 1

def get_years():
    return q("SELECT YearID FROM YearDate ORDER BY YearID")

# ══════════════════════════════════════════════════════════════════════════════
# 1B  Mission
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/")
@app.route("/mission")
def mission():
    personas = [
        {"name":"Sarah Mitchell","role":"Health Journalist, Reuters",
         "needs":["Find story ideas","Unbiased data","Compare across regions"],
         "link":"/infection/burden","btn":"Explore as Sarah →"},
        {"name":"Ryan Clinton","role":"Public Health Policymaker, World Bank",
         "needs":["Compare income tiers","Justify aid allocation","Identify intervention priorities"],
         "link":"/infection/burden","btn":"Explore as Ryan →"},
    ]
    team = q("SELECT phase AS label FROM Economy LIMIT 2")  # SQL 1: raw retrieval
    pages = [
        ("1A","LANDING",    "Snapshot of the global dataset",            "#",                       False),
        ("1B","MISSION",    "This page (you are here)",                  "/mission",                True),
        ("2A","COVERAGE",   "Vaccination rates by country & region",     "#",                       False),
        ("2B","BURDEN",     "Disease cases by income tier",              "/infection/burden",       False),
        ("3A","IMPROVEMENT","Top countries by rate jump",                "#",                       False),
        ("3B","ABOVE-AVG",  "Countries exceeding global infection rate", "/infection/above-average",False),
    ]
    return render_template("mission.html", personas=personas, team=team, pages=pages)

# ══════════════════════════════════════════════════════════════════════════════
# 2B  Disease Burden by Income Tier
# ══════════════════════════════════════════════════════════════════════════════

def make_burden_bar(rows):
    if not rows:
        return None
    labels = [r["country"] for r in rows[:20]]
    vals   = [r["rate_per_100k"] for r in rows[:20]]
    colors = ["#c40000" if v>10 else "#e8a000" if v>2 else "#1a7a3a" for v in vals]
    h = max(3, len(labels)*0.35)
    fig, ax = plt.subplots(figsize=(8,h), facecolor="#fafafa")
    ax.set_facecolor("#fafafa")
    ax.barh(labels, vals, color=colors, height=0.6)
    ax.set_xlabel("Cases per 100,000", fontsize=7.5, color="#888")
    ax.tick_params(labelsize=7.5, colors="#555")
    ax.spines[["top","right","bottom"]].set_visible(False)
    ax.spines["left"].set_color("#e0e0e0")
    p1=mpatches.Patch(color="#c40000",label=">10 per 100k")
    p2=mpatches.Patch(color="#e8a000",label="2–10 per 100k")
    p3=mpatches.Patch(color="#1a7a3a",label="<2 per 100k")
    ax.legend(handles=[p1,p2,p3],fontsize=6.5,loc="lower right",framealpha=0.8)
    fig.tight_layout(pad=0.5)
    return fig_to_b64(fig)

def make_tier_bar(tier_data):
    """Grouped bar chart: avg rate per income tier."""
    if not tier_data:
        return None
    labels = [t["economy"] for t in tier_data]
    vals   = [t["avg_rate"] or 0 for t in tier_data]
    colors = ["#1a7a3a","#e8a000","#e85d26","#c40000"][:len(labels)]
    fig, ax = plt.subplots(figsize=(7,2.8), facecolor="#fafafa")
    ax.set_facecolor("#fafafa")
    x = range(len(labels))
    bars = ax.bar(x, vals, color=colors, width=0.5)
    for bar,val in zip(bars,vals):
        ax.text(bar.get_x()+bar.get_width()/2, val+0.1,
                f"{val:.1f}", ha="center", va="bottom", fontsize=7.5, color="#444")
    ax.set_ylabel("Avg Rate / 100k", fontsize=7.5, color="#888")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=12, ha="right", fontsize=7)
    ax.tick_params(labelsize=7, colors="#555")
    ax.spines[["top","right"]].set_visible(False)
    ax.spines[["left","bottom"]].set_color("#e0e0e0")
    fig.tight_layout(pad=0.5)
    return fig_to_b64(fig)

@app.route("/infection/burden")
def burden():
    inf_types = get_infection_types()
    economies = get_economies()
    years     = get_years()

    # SQL 2: filter by user input
    inf_type = request.args.get("inf_type","MEA")
    economy  = request.args.get("economy","")
    year     = request.args.get("year","2022")
    sort_col = request.args.get("sort","rate")
    sort_dir = request.args.get("dir","desc")
    page     = max(1,int(request.args.get("page",1)))
    per_page = int(request.args.get("per_page",10))
    offset   = (page-1)*per_page
    view     = request.args.get("view","table")

    where = ["i.inf_type=?","i.year=?","p.population>0"]
    args  = [inf_type, year]
    if economy: where.append("c.economy=?"); args.append(economy)
    wsql = " AND ".join(where)

    total = q1(f"""
        SELECT COUNT(*) AS cnt
        FROM InfectionData i
        JOIN Country c ON i.country=c.CountryID
        JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
        WHERE {wsql}""", args)["cnt"]

    # SQL 3: sort by user-chosen column
    col_map = {"rate":"rate_per_100k","country":"c.name","cases":"i.cases"}
    ocol = col_map.get(sort_col,"rate_per_100k")
    odir = "ASC" if sort_dir=="asc" else "DESC"

    # SQL 5: 5-table join; SQL 1: explicit column retrieval
    rows = q(f"""
        SELECT c.name AS country, e.phase AS economy,
               it.description AS disease, i.year, i.cases,
               ROUND(i.cases*100000.0/p.population,2) AS rate_per_100k
        FROM InfectionData  i
        JOIN Country        c  ON i.country =c.CountryID
        JOIN Economy        e  ON c.economy =e.economyID
        JOIN Infection_Type it ON i.inf_type=it.id
        JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
        WHERE {wsql}
        ORDER BY {ocol} {odir}
        LIMIT ? OFFSET ?""", args+[per_page,offset])

    # SQL 4: GROUP BY income tier — aggregation
    tier = q("""
        SELECT e.economyID, e.phase AS economy,
               COUNT(DISTINCT i.country)                     AS countries,
               ROUND(SUM(i.cases),0)                         AS total_cases,
               ROUND(AVG(i.cases*100000.0/p.population),2)  AS avg_rate
        FROM InfectionData  i
        JOIN Country        c ON i.country=c.CountryID
        JOIN Economy        e ON c.economy=e.economyID
        JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
        WHERE i.inf_type=? AND i.year=? AND p.population>0
        GROUP BY e.economyID,e.phase ORDER BY e.economyID""", [inf_type,year])

    hi  = next((t for t in tier if t["economyID"]==1),None)
    lmi = next((t for t in tier if t["economyID"]==3),None)
    policy = None
    if hi and lmi and hi.get("avg_rate") and hi["avg_rate"]>0 and lmi.get("avg_rate"):
        ratio = round(lmi["avg_rate"]/hi["avg_rate"],1)
        policy = (f"Lower Middle Income tier burden is approximately {ratio}× the "
                  f"High Income tier in {year} — supporting targeted Gavi funding allocation.")

    total_pages = max(1,math.ceil(total/per_page))
    chart_img = make_burden_bar(rows) if view=="chart" else None
    tier_img  = make_tier_bar(tier)   if view in ("chart","table") else None

    return render_template("burden.html",
        rows=rows, tier=tier, policy=policy,
        inf_types=inf_types, economies=economies, years=years,
        sel_inf_type=inf_type, sel_economy=economy, sel_year=year,
        sort_col=sort_col, sort_dir=sort_dir, view=view,
        page=page, per_page=per_page, total=total,
        total_pages=total_pages, offset=offset,
        chart_img=chart_img, tier_img=tier_img)

# ══════════════════════════════════════════════════════════════════════════════
# 3B  Countries Above Global Average
# ══════════════════════════════════════════════════════════════════════════════

def make_multiplier_bar(rows):
    if not rows:
        return None
    labels = [r["country"] for r in rows[:20]]
    mults  = [r["multiplier"] for r in rows[:20]]
    colors = ["#c40000" if r["priority"]=="High" else
              "#e8a000" if r["priority"]=="Medium" else "#1a7a3a"
              for r in rows[:20]]
    h = max(3, len(labels)*0.38)
    fig, ax = plt.subplots(figsize=(8,h), facecolor="#fafafa")
    ax.set_facecolor("#fafafa")
    bars = ax.barh(labels, mults, color=colors, height=0.6)
    ax.axvline(1.0, color="#888", linewidth=1, linestyle="--")
    ax.set_xlabel("× Global Average", fontsize=7.5, color="#888")
    ax.tick_params(labelsize=7.5, colors="#555")
    ax.spines[["top","right","bottom"]].set_visible(False)
    ax.spines["left"].set_color("#e0e0e0")
    for bar,val in zip(bars,mults):
        ax.text(val+0.02, bar.get_y()+bar.get_height()/2,
                f"{val}×", va="center", fontsize=6.5, color="#444")
    p1=mpatches.Patch(color="#c40000",label="High priority")
    p2=mpatches.Patch(color="#e8a000",label="Medium priority")
    p3=mpatches.Patch(color="#1a7a3a",label="Low priority")
    ax.legend(handles=[p1,p2,p3],fontsize=6.5,loc="lower right",framealpha=0.8)
    fig.tight_layout(pad=0.5)
    return fig_to_b64(fig)

def make_scatter(rows, global_rate):
    if not rows:
        return None
    eco_map = {"High Income":1,"Upper Middle Income":2,
               "Lower Middle Income":3,"Low Income":4}
    xs = [eco_map.get(r["economy"],2.5) for r in rows]
    ys = [r["rate_per_100k"] for r in rows]
    cs = ["#c40000" if r["priority"]=="High" else
          "#e8a000" if r["priority"]=="Medium" else "#1a7a3a" for r in rows]
    fig, ax = plt.subplots(figsize=(7,3.5), facecolor="#fafafa")
    ax.set_facecolor("#fafafa")
    ax.scatter(xs, ys, c=cs, s=50, alpha=0.75, zorder=2)
    ax.axhline(global_rate, color="#e85d26", linewidth=1.5,
               linestyle="--", label=f"Global avg: {global_rate}")
    ax.set_xticks([1,2,3,4])
    ax.set_xticklabels(["High","Upper Mid","Lower Mid","Low"],
                       fontsize=7, rotation=0)
    ax.set_ylabel("Rate per 100,000", fontsize=7.5, color="#888")
    ax.set_xlabel("Income Tier", fontsize=7.5, color="#888")
    ax.tick_params(labelsize=7, colors="#888")
    ax.legend(fontsize=7)
    ax.spines[["top","right"]].set_visible(False)
    ax.spines[["left","bottom"]].set_color("#e0e0e0")
    fig.tight_layout(pad=0.5)
    return fig_to_b64(fig)

@app.route("/infection/above-average")
def above_average():
    inf_types = get_infection_types()
    years     = get_years()

    inf_type = request.args.get("inf_type","MEA")
    year     = request.args.get("year","2020")
    sort_col = request.args.get("sort","multiplier")
    sort_dir = request.args.get("dir","desc")
    page     = max(1,int(request.args.get("page",1)))
    per_page = int(request.args.get("per_page",10))
    offset   = (page-1)*per_page
    view     = request.args.get("view","table")

    # SQL 4: global aggregate — SUM cases / SUM pop
    glob = q1("""
        SELECT ROUND(SUM(i.cases)*100000.0/SUM(p.population),4) AS global_rate,
               COUNT(DISTINCT i.country) AS total_countries
        FROM InfectionData i
        JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
        WHERE i.inf_type=? AND i.year=? AND p.population>0""", [inf_type,year])
    global_rate = glob.get("global_rate") or 0
    safe = global_rate if global_rate else 1

    total = q1("""
        SELECT COUNT(*) AS cnt FROM (
          SELECT i.country FROM InfectionData i
          JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
          WHERE i.inf_type=? AND i.year=? AND p.population>0
            AND (i.cases*100000.0/p.population)>?)
    """, [inf_type,year,global_rate])["cnt"]

    # SQL 3: sort by computed column
    col_map = {"multiplier":"multiplier","rate":"rate_per_100k","country":"c.name"}
    ocol = col_map.get(sort_col,"multiplier")
    odir = "ASC" if sort_dir=="asc" else "DESC"

    # SQL 2+5: filter above global, 5-table join
    rows = q(f"""
        SELECT c.name AS country, r.region, e.phase AS economy,
               ROUND(i.cases*100000.0/p.population,2)         AS rate_per_100k,
               ROUND((i.cases*100000.0/p.population)/{safe},1) AS multiplier,
               CASE WHEN (i.cases*100000.0/p.population)>={safe*3}   THEN 'High'
                    WHEN (i.cases*100000.0/p.population)>={safe*1.5} THEN 'Medium'
                    ELSE 'Low' END AS priority
        FROM InfectionData  i
        JOIN Country        c ON i.country=c.CountryID
        JOIN Region         r ON c.region =r.RegionID
        JOIN Economy        e ON c.economy=e.economyID
        JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
        WHERE i.inf_type=? AND i.year=? AND p.population>0
          AND (i.cases*100000.0/p.population)>?
        ORDER BY {ocol} {odir}
        LIMIT ? OFFSET ?""", [inf_type,year,global_rate,per_page,offset])

    # SQL 4: count low-income in top-10 outliers
    li_count = q1("""
        SELECT COUNT(*) AS cnt FROM (
          SELECT c.economy FROM InfectionData i
          JOIN Country c ON i.country=c.CountryID
          JOIN CountryPopulation p ON i.country=p.country AND i.year=p.year
          WHERE i.inf_type=? AND i.year=? AND p.population>0
            AND (i.cases*100000.0/p.population)>? AND c.economy>=3
          ORDER BY (i.cases*100000.0/p.population) DESC LIMIT 10)
    """, [inf_type,year,global_rate])["cnt"]

    total_pages = max(1,math.ceil(total/per_page))
    chart_img   = make_multiplier_bar(rows)  if view=="chart"   else None
    scatter_img = make_scatter(rows,global_rate) if view=="scatter" else None

    return render_template("above_average.html",
        rows=rows, inf_types=inf_types, years=years,
        sel_inf_type=inf_type, sel_year=year,
        global_rate=global_rate,
        global_total_countries=glob.get("total_countries",0),
        above_count=total, li_count=li_count,
        sort_col=sort_col, sort_dir=sort_dir, view=view,
        page=page, per_page=per_page, total=total,
        total_pages=total_pages, offset=offset,
        chart_img=chart_img, scatter_img=scatter_img)

if __name__ == "__main__":
    app.run(debug=True, port=5051, host="0.0.0.0")
