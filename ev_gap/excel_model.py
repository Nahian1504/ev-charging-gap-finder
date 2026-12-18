from pathlib import Path

import pandas as pd
import xlsxwriter

from . import config
from .revenue import add_revenue, scenario

FORMATS = {"%": "0.0%", "$/kWh": "$0.0000", "$": "$#,##0", "kWh": "0.00"}
HEADER_ROW = 4  
FIRST = HEADER_ROW + 1


def write_workbook(path: Path, priority: pd.DataFrame, zips: pd.DataFrame, note: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    book = xlsxwriter.Workbook(str(path), {"nan_inf_to_errors": False})
    book.formats[0].set_font_name("Arial")
    book.formats[0].set_font_size(10)

    def fmt(**kw):
        return book.add_format({"font_name": "Arial", "font_size": 10, **kw})

    styles = {
        "title": fmt(bold=True, font_size=14),
        "note": fmt(font_color="#595959"),
        "wrap": fmt(text_wrap=True, valign="top"),
        "head": fmt(bold=True, bg_color="#1F3864", font_color="white", text_wrap=True, valign="vcenter"),
        "text": fmt(),
        "bold": fmt(bold=True),
        "select": fmt(bold=True, bg_color="#FFFF00", font_color="#0000FF", align="center"),
    }
    model = book.add_worksheet("Top 10 Model")
    inputs = book.add_worksheet("Assumptions")
    data = book.add_worksheet("All ZIPs")

    _assumptions(book, inputs, styles, fmt)
    _model(model, styles, fmt, priority.head(config.TOP_N), note)
    _all_zips(data, styles, fmt, zips)
    book.close()


def _assumptions(book, ws, styles, fmt) -> None:
    base = scenario("Base")
    ws.hide_gridlines(2)
    ws.write("A1", "Assumptions", styles["title"])
    ws.write("A2", "Pick a scenario in B3. Blue cells are inputs you can edit.", styles["note"])
    ws.write("A3", "Scenario", styles["bold"])
    ws.write("B3", "Base", styles["select"])
    ws.data_validation("B3", {"validate": "list", "source": ["Low", "Base", "High"]})
    heads = ["Assumption", "Active", "Unit", "Low", "Base", "High", "Source"]
    for col, name in enumerate(heads):
        ws.write(HEADER_ROW, col, name, styles["head"])
    for i, (key, (label, unit, *values, source)) in enumerate(config.ASSUMPTIONS.items()):
        row = FIRST + i
        number = FORMATS.get(unit, "#,##0.0" if unit == "kW" else "#,##0")
        ws.write(row, 0, label, styles["wrap"])
        formula = f"=INDEX(D{row + 1}:F{row + 1},MATCH($B$3,$D$5:$F$5,0))"
        ws.write_formula(row, 1, formula, fmt(num_format=number, bold=True), base[key])
        ws.write(row, 2, unit, styles["text"])
        for j, value in enumerate(values):
            ws.write(row, 3 + j, value, fmt(num_format=number, font_color="#0000FF"))
        ws.write(row, 6, source, styles["wrap"])
        book.define_name(key, f"=Assumptions!$B${row + 1}")
    ws.set_column("A:A", 44)
    ws.set_column("B:F", 11)
    ws.set_column("G:G", 80)
    ws.freeze_panes(FIRST, 1)


def _model(ws, styles, fmt, top: pd.DataFrame, note: str) -> None:
    ws.hide_gridlines(2)
    ws.write("A1", "Top 10 underserved ZIP codes: revenue and utilization", styles["title"])
    ws.write("A2", note, styles["note"])
    ws.write("A3", "Scenario", styles["bold"])
    ws.write_formula("B3", "=Assumptions!B3", styles["bold"], "Base")
    ws.write(
        "C3",
        "Utilization above 100% means demand exceeds what local ports could deliver all day.",
        styles["note"],
    )

    public = "{bev}*miles_per_day*kwh_per_mile*public_share"
    money, whole, pct = "$#,##0;($#,##0);-", "#,##0;(#,##0);-", "0.0%"
    # header, source column, formula (or None for data), number format, width
    columns = [
        ("Rank", "priority_rank", None, "0", 10),
        ("ZIP", "zip", None, "@", 8),
        ("County", "county", None, "@", 13),
        ("EVs", "ev_count", None, whole, 9),
        ("Battery EVs", "bev_count", None, whole, 9),
        ("Level 2 ports", "l2_ports", None, whole, 9),
        ("DC fast ports", "dcfc_ports", None, whole, 9),
        ("EVs per port", "evs_per_port", '=IF(F{r}+G{r}=0,"No ports",D{r}/(F{r}+G{r}))', "0.0", 10),
        ("Public charging demand (kWh/day)", "public_kwh_day", "=" + public, whole, 13),
        (
            "Potential revenue, all public charging ($/day)",
            "potential_revenue_day",
            "=I{r}*(dcfc_share*dcfc_price+(1-dcfc_share)*l2_price)",
            money,
            15,
        ),
        (
            "Implied DC fast utilization",
            "dcfc_utilization",
            '=IF(G{r}=0,"No ports",I{r}*dcfc_share/(G{r}*24*dcfc_avg_kw))',
            pct,
            12,
        ),
        (
            "Implied Level 2 utilization",
            "l2_utilization",
            '=IF(F{r}=0,"No ports",I{r}*(1-dcfc_share)/(F{r}*24*l2_avg_kw))',
            pct,
            12,
        ),
        (
            "Unserved DC fast demand (kWh/day)",
            "unserved_kwh_day",
            "=MAX(0,I{r}*dcfc_share-G{r}*24*dcfc_avg_kw*target_util)",
            whole,
            13,
        ),
        (
            "New site sales (kWh/day)",
            "new_site_kwh_day",
            "=MIN(M{r},new_ports*24*dcfc_avg_kw*target_util)",
            whole,
            11,
        ),
        (
            "New site utilization",
            "new_site_utilization",
            "=N{r}/(new_ports*24*dcfc_avg_kw)",
            pct,
            11,
        ),
        ("New site revenue ($/day)", "new_site_revenue_day", "=N{r}*dcfc_price", money, 11),
        ("New site revenue ($/year)", "new_site_revenue_year", "=P{r}*365", money, 12),
        (
            "New site profit before capital ($/year)",
            "new_site_profit_year",
            "=N{r}*365*(dcfc_price-energy_cost)-new_ports*opex_per_port",
            money,
            14,
        ),
        (
            "Payback (years)",
            "payback_years",
            '=IF(R{r}<=0,"None",new_ports*capex_per_port/R{r})',
            "0.0",
            10,
        ),
    ]
    values = add_revenue(top, scenario("Base"))
    for col, (name, *_rest, width) in enumerate(columns):
        ws.write(HEADER_ROW, col, name, styles["head"])
        ws.set_column(col, col, width)
    ws.set_row(HEADER_ROW, 62)
    blanks = {"payback_years": "None"}
    for i, record in enumerate(values.to_dict("records")):
        row = FIRST + i
        for col, (_name, source, formula, number, _width) in enumerate(columns):
            value = record[source]
            if formula is None:
                align = "left" if source in ("priority_rank", "zip", "county") else "right"
                ws.write(row, col, value, fmt(num_format=number, align=align))
                continue
            if pd.isna(value):
                value = blanks.get(source, "No ports")
            text = formula.format(r=row + 1, bev=f"E{row + 1}")
            ws.write_formula(row, col, text, fmt(num_format=number, align="right"), value)

    if len(values):
        total = FIRST + len(values)
        bold = {"bold": True, "top": 1}
        ws.write(total, 0, "Total", fmt(**bold))
        for col, (_name, source, _formula, number, _width) in enumerate(columns[1:], start=1):
            if source in ("zip", "county") or number not in (money, whole):
                ws.write_blank(total, col, None, fmt(**bold))
                continue
            letter = xlsxwriter.utility.xl_col_to_name(col)
            formula = f"=SUM({letter}{FIRST + 1}:{letter}{total})"
            ws.write_formula(total, col, formula, fmt(num_format=number, **bold), values[source].sum())
    ws.freeze_panes(FIRST, 3)


def _all_zips(ws, styles, fmt, zips: pd.DataFrame) -> None:
    columns = {
        "zip": ("ZIP", "@", 8),
        "county": ("County", "@", 14),
        "utility": ("Utility", "@", 36),
        "ev_count": ("EVs", "#,##0", 9),
        "bev_count": ("Battery EVs", "#,##0", 9),
        "station_count": ("Stations", "#,##0", 9),
        "l2_ports": ("Level 2 ports", "#,##0", 9),
        "dcfc_ports": ("DC fast ports", "#,##0", 9),
        "evs_per_port": ("EVs per port", "0.0", 10),
        "port_gap": ("Port gap vs state average", "0.0", 12),
        "nearby_evs_per_port": ("EVs per port within 5 miles", "0.0", 13),
        "access_level": ("Access level", "@", 20),
    }
    ordered = zips.sort_values("port_gap", ascending=False)
    for col, (source, (name, number, width)) in enumerate(columns.items()):
        ws.write(0, col, name, styles["head"])
        ws.set_column(col, col, width)
        cell = fmt(num_format=number)
        for row, value in enumerate(ordered[source], start=1):
            if pd.isna(value):
                ws.write_blank(row, col, None, cell)
            else:
                ws.write(row, col, value, cell)
    ws.set_row(0, 32)
    ws.freeze_panes(1, 1)
    ws.autofilter(0, 0, len(ordered), len(columns) - 1)
