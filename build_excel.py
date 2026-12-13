#!/usr/bin/env python3
"""
build_excel.py - builds excel/swap_network_dashboard.xlsx from the database.

The station-day table comes straight from SQL (sql/09_station_day_export.sql).
Every other number in the workbook is an Excel formula on top of it
(SUMIFS, COUNTIFS, LARGE, IF), so changing an assumption updates everything.

    python3 build_excel.py
"""
import csv
import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).parent
FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
HEAD_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
BODY = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
INPUT = Font(name=FONT, size=10, color="0000FF")          # blue = an input you can change
TITLE = Font(name=FONT, size=14, bold=True, color="1F4E78")
NOTE = Font(name=FONT, size=9, italic=True, color="595959")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
THIN = Side(style="thin", color="BFBFBF")
RS = '"Rs "#,##0'
PCT = "0.0%"
NUM = "#,##0"
DEC = "#,##0.0"


def query(con, name):
    cur = con.execute((ROOT / "sql" / name).read_text())
    return [d[0] for d in cur.description], cur.fetchall()


def header_row(ws, row, headers, widths=None):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font, cell.fill = HEAD_FONT, HEAD_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30
    if widths:
        for c, w in enumerate(widths, 1):
            ws.column_dimensions[ws.cell(row=1, column=c).column_letter].width = w


def style_body(ws, first_row, last_row, ncols, formats):
    for r in range(first_row, last_row + 1):
        for c in range(1, ncols + 1):
            cell = ws.cell(row=r, column=c)
            if cell.font.color is None or cell.font.color.rgb in (None, "FF000000"):
                cell.font = BODY
            cell.border = Border(bottom=THIN)
            fmt = formats.get(c)
            if fmt:
                cell.number_format = fmt


def finish_chart(chart):
    chart.roundedCorners = False
    if chart.legend is not None:
        chart.legend.overlay = False
    if chart.title is not None:
        chart.title.overlay = False
    chart.x_axis.delete = False
    chart.y_axis.delete = False


def main():
    con = sqlite3.connect(ROOT / "data" / "swap_network.db")
    wb = Workbook()

    # ---------------------------------------------------------------- Read me
    ws = wb.active
    ws.title = "Read me"
    lines = [
        ("Battery-swap network: where the network loses swaps, and what to do about it", TITLE),
        ("Synthetic data: one simulated quarter (Jul-Sep 2026) for a 24-station network in Delhi NCR. "
         "No real company's data is used.", NOTE),
        ("", BODY),
        ("Sheets", BOLD),
        ("Dashboard - headline numbers and charts", BODY),
        ("Stations - utilisation, stock-outs, revenue and a suggested action for each station", BODY),
        ("Sep P&L - September revenue, costs, contribution and breakeven swaps per station", BODY),
        ("Zones - the same numbers by zone", BODY),
        ("Hours - requests and stock-outs by hour of the day (from sql/03_peak_hours.sql)", BODY),
        ("Retention - 60-day retention by early stock-outs (from sql/06_driver_retention.sql)", BODY),
        ("What-if - the quarter re-simulated with 30 batteries moved (from generate_data.py --what-if)", BODY),
        ("Assumptions - prices, costs and thresholds; blue cells are inputs you can change", BODY),
        ("StationDay - one row per station per day, exported by sql/09_station_day_export.sql", BODY),
        ("", BODY),
        ("Every number outside StationDay, Hours, Retention and What-if is a formula.", NOTE),
    ]
    for i, (text, font) in enumerate(lines, 1):
        ws.cell(row=i, column=1, value=text).font = font
    ws.column_dimensions["A"].width = 110

    # ---------------------------------------------------------- Assumptions
    wa = wb.create_sheet("Assumptions")
    header_row(wa, 1, ["Assumption", "Value", "Unit", "Note"], [40, 12, 26, 48])
    assumptions = [
        ("Price per swap: e-rickshaw", 135, "Rs", "assumed list price", RS),
        ("Price per swap: 2W delivery", 65, "Rs", "assumed list price", RS),
        ("Energy cost per swap: e-rickshaw", 40, "Rs", "about 4 kWh at Rs 9/kWh plus charger losses", RS),
        ("Energy cost per swap: 2W delivery", 18, "Rs", "about 1.8 kWh at Rs 9/kWh plus charger losses", RS),
        ("Staff cost per station per month", 33000, "Rs", "two attendants", RS),
        ("Battery cost per battery per month", 1100, "Rs", "lease or depreciation", RS),
        ("Open hours per day", 17, "hours", "06:00 to 23:00", NUM),
        ("Hours to recharge one battery", 2, "hours", "", NUM),
        ("Swaps one battery can serve per day", "=B8/B9", "swaps", "open hours / recharge hours", DEC),
        ("High utilisation threshold", 0.8, "", "at or above: add batteries", PCT),
        ("Low utilisation threshold", 0.45, "", "below, with 24+ batteries: give batteries", PCT),
        ("Days in September", 30, "days", "", NUM),
    ]
    for r, (name, val, unit, note, fmt) in enumerate(assumptions, 2):
        wa.cell(row=r, column=1, value=name).font = BODY
        v = wa.cell(row=r, column=2, value=val)
        v.number_format = fmt
        if isinstance(val, str):
            v.font = BODY
        else:
            v.font, v.fill = INPUT, INPUT_FILL
        wa.cell(row=r, column=3, value=unit).font = BODY
        wa.cell(row=r, column=4, value=note).font = NOTE
    A = {"energy_3w": "Assumptions!$B$4", "energy_2w": "Assumptions!$B$5",
         "staff": "Assumptions!$B$6", "per_battery": "Assumptions!$B$7",
         "per_day": "Assumptions!$B$10", "high": "Assumptions!$B$11",
         "low": "Assumptions!$B$12", "sep_days": "Assumptions!$B$13"}

    # ----------------------------------------------------------- StationDay
    wd = wb.create_sheet("StationDay")
    headers, rows = query(con, "09_station_day_export.sql")
    header_row(wd, 1, headers, [12, 10, 11, 13, 13, 10, 10, 11, 10, 12, 12, 12, 14])
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            wd.cell(row=r, column=c, value=v).font = BODY
    last = len(rows) + 1
    for r in range(2, last + 1):
        for c in (12, 13):
            wd.cell(row=r, column=c).number_format = RS
    table = Table(displayName="StationDay", ref=f"A1:M{last}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    wd.add_table(table)
    wd.freeze_panes = "A2"

    def col(letter):
        return f"StationDay!${letter}$2:${letter}${last}"

    # -------------------------------------------------------------- Stations
    wsn = wb.create_sheet("Stations")
    _, util_rows = query(con, "02_station_utilisation.sql")          # busiest first
    rent = dict(con.execute("SELECT station_id, monthly_rent FROM stations"))
    st_headers = ["Station", "Zone", "Area type", "Batteries", "Monthly rent", "Days open",
                  "Requests", "Completed", "Stock-outs", "Swaps per day", "Capacity per day",
                  "Utilisation", "Stock-out rate", "Revenue (quarter)", "Lost revenue (quarter)",
                  "Suggested action"]
    header_row(wsn, 1, st_headers, [9, 12, 12, 10, 12, 9, 10, 11, 10, 10, 10, 11, 11, 15, 15, 16])
    n = len(util_rows)
    for i, row in enumerate(util_rows):
        r = i + 2
        sid, zone, area, batteries = row[0], row[1], row[2], row[3]
        values = [sid, zone, area, batteries, rent[sid],
                  f"=COUNTIFS({col('C')},$A{r})",
                  f"=SUMIFS({col('G')},{col('C')},$A{r})",
                  f"=SUMIFS({col('H')},{col('C')},$A{r})",
                  f"=SUMIFS({col('I')},{col('C')},$A{r})",
                  f"=H{r}/F{r}",
                  f"=D{r}*{A['per_day']}",
                  f"=J{r}/K{r}",
                  f"=I{r}/G{r}",
                  f"=SUMIFS({col('L')},{col('C')},$A{r})",
                  f"=SUMIFS({col('M')},{col('C')},$A{r})",
                  f'=IF(L{r}>={A["high"]},"Add batteries",IF(AND(L{r}<{A["low"]},D{r}>=24),"Give batteries","Hold"))']
        for c, v in enumerate(values, 1):
            wsn.cell(row=r, column=c, value=v)
    tot = n + 3
    wsn.cell(row=tot, column=1, value="Network").font = BOLD
    for c, letter in ((4, "D"), (7, "G"), (8, "H"), (9, "I"), (14, "N"), (15, "O")):
        wsn.cell(row=tot, column=c, value=f"=SUM({letter}2:{letter}{n + 1})").font = BOLD
    wsn.cell(row=tot, column=13, value=f"=I{tot}/G{tot}").font = BOLD
    style_body(wsn, 2, n + 1, 16, {4: NUM, 5: RS, 6: NUM, 7: NUM, 8: NUM, 9: NUM, 10: DEC,
                                   11: NUM, 12: PCT, 13: PCT, 14: RS, 15: RS})
    for c, fmt in ((4, NUM), (7, NUM), (8, NUM), (9, NUM), (13, PCT), (14, RS), (15, RS)):
        wsn.cell(row=tot, column=c).number_format = fmt
    wsn.conditional_formatting.add(f"L2:L{n + 1}", ColorScaleRule(
        start_type="num", start_value=0.2, start_color="F8696B",
        mid_type="num", mid_value=0.55, mid_color="FFEB84",
        end_type="num", end_value=0.9, end_color="63BE7B"))
    wsn.conditional_formatting.add(f"M2:M{n + 1}", DataBarRule(
        start_type="num", start_value=0, end_type="max", color="F8696B"))
    wsn.freeze_panes = "B2"

    # --------------------------------------------------------------- Sep P&L
    wp = wb.create_sheet("Sep P&L")
    full_sep = [r for r in con.execute(
        "SELECT station_id, zone, batteries, monthly_rent FROM stations "
        "WHERE open_date <= '2026-09-01' ORDER BY station_id")]
    p_headers = ["Station", "Zone", "Batteries", "Monthly rent", "Swaps (Sep)", "Revenue (Sep)",
                 "Energy cost", "Rent", "Staff", "Battery cost", "Contribution", "Margin",
                 "Swaps per day", "Breakeven swaps per day"]
    header_row(wp, 1, p_headers, [9, 12, 10, 12, 11, 13, 12, 11, 11, 12, 13, 9, 10, 12])
    sep = '"2026-09"'
    for i, (sid, zone, bat, rent_m) in enumerate(full_sep):
        r = i + 2
        values = [sid, zone, bat, rent_m,
                  f"=SUMIFS({col('H')},{col('C')},$A{r},{col('B')},{sep})",
                  f"=SUMIFS({col('L')},{col('C')},$A{r},{col('B')},{sep})",
                  f"=SUMIFS({col('J')},{col('C')},$A{r},{col('B')},{sep})*{A['energy_3w']}"
                  f"+SUMIFS({col('K')},{col('C')},$A{r},{col('B')},{sep})*{A['energy_2w']}",
                  f"=D{r}",
                  f"={A['staff']}",
                  f"=C{r}*{A['per_battery']}",
                  f"=F{r}-G{r}-H{r}-I{r}-J{r}",
                  f"=K{r}/F{r}",
                  f"=E{r}/{A['sep_days']}",
                  f"=(H{r}+I{r}+J{r})/((F{r}-G{r})/E{r})/{A['sep_days']}"]
        for c, v in enumerate(values, 1):
            wp.cell(row=r, column=c, value=v)
    m = len(full_sep)
    style_body(wp, 2, m + 1, 14, {3: NUM, 4: RS, 5: NUM, 6: RS, 7: RS, 8: RS, 9: RS, 10: RS,
                                  11: RS, 12: PCT, 13: DEC, 14: DEC})
    wp.conditional_formatting.add(f"K2:K{m + 1}", ColorScaleRule(
        start_type="min", start_color="F8696B", end_type="max", end_color="63BE7B"))
    wp.cell(row=m + 3, column=1,
            value="Contribution = revenue minus energy, rent, staff and battery costs; "
                  "it excludes head-office costs and station set-up capex.").font = NOTE
    wp.freeze_panes = "B2"

    # ----------------------------------------------------------------- Zones
    wz = wb.create_sheet("Zones")
    zones = [z for (z,) in con.execute("SELECT DISTINCT zone FROM stations ORDER BY zone")]
    header_row(wz, 1, ["Zone", "Stations", "Batteries", "Requests", "Completed", "Stock-outs",
                       "Stock-out rate", "Revenue (quarter)", "Lost revenue (quarter)"],
               [13, 9, 10, 11, 11, 11, 11, 15, 15])
    rng = lambda letter: f"Stations!${letter}$2:${letter}${n + 1}"
    for i, z in enumerate(zones):
        r = i + 2
        values = [z, f"=COUNTIF({rng('B')},$A{r})", f"=SUMIFS({rng('D')},{rng('B')},$A{r})",
                  f"=SUMIFS({rng('G')},{rng('B')},$A{r})", f"=SUMIFS({rng('H')},{rng('B')},$A{r})",
                  f"=SUMIFS({rng('I')},{rng('B')},$A{r})", f"=F{r}/D{r}",
                  f"=SUMIFS({rng('N')},{rng('B')},$A{r})", f"=SUMIFS({rng('O')},{rng('B')},$A{r})"]
        for c, v in enumerate(values, 1):
            wz.cell(row=r, column=c, value=v)
    style_body(wz, 2, len(zones) + 1, 9, {2: NUM, 3: NUM, 4: NUM, 5: NUM, 6: NUM, 7: PCT, 8: RS, 9: RS})

    # ----------------------------------------------------------------- Hours
    wh = wb.create_sheet("Hours")
    h_headers, h_rows = query(con, "03_peak_hours.sql")
    header_row(wh, 1, ["Hour", "Requests", "Stock-outs", "Stock-out rate", "Share of all stock-outs"],
               [8, 11, 11, 12, 14])
    for i, row in enumerate(h_rows):
        r = i + 2
        wh.cell(row=r, column=1, value=f"{row[0]:02d}:00")
        wh.cell(row=r, column=2, value=row[1])
        wh.cell(row=r, column=3, value=row[2])
        wh.cell(row=r, column=4, value=f"=C{r}/B{r}")
        wh.cell(row=r, column=5, value=f"=C{r}/SUM($C$2:$C${len(h_rows) + 1})")
    hl = len(h_rows) + 1
    style_body(wh, 2, hl, 5, {2: NUM, 3: NUM, 4: PCT, 5: PCT})
    wh.cell(row=hl + 2, column=1, value="Source: sql/03_peak_hours.sql").font = NOTE

    # ------------------------------------------------------------- Retention
    wr = wb.create_sheet("Retention")
    _, r_rows = query(con, "06_driver_retention.sql")
    header_row(wr, 1, ["Stock-outs in first 14 days", "July sign-ups", "Still active after 60 days"],
               [26, 13, 16])
    for i, row in enumerate(r_rows):
        r = i + 2
        wr.cell(row=r, column=1, value=row[0])
        wr.cell(row=r, column=2, value=row[1])
        wr.cell(row=r, column=3, value=round(row[2] / 100, 3))
    style_body(wr, 2, len(r_rows) + 1, 3, {2: NUM, 3: PCT})
    wr.cell(row=len(r_rows) + 3, column=1, value="Source: sql/06_driver_retention.sql").font = NOTE

    # --------------------------------------------------------------- What-if
    ww = wb.create_sheet("What-if")
    ww.cell(row=1, column=1,
            value="Same quarter, re-simulated with 6 batteries moved from each quiet station "
                  "to a busy one (generate_data.py --what-if)").font = BOLD
    header_row(ww, 3, ["From station", "To station", "Batteries"], [22, 14, 14, 14, 12])
    with open(ROOT / "data" / "what_if_moves.csv") as f:
        moves = list(csv.reader(f))[1:]
    for i, (a, b, k) in enumerate(moves):
        for c, v in enumerate((a, b, int(k)), 1):
            ww.cell(row=4 + i, column=c, value=v).font = BODY
    mrow = 4 + len(moves) + 1
    header_row(ww, mrow, ["Metric", "Current", "After rebalance", "Change", "Change %"])
    with open(ROOT / "data" / "what_if_rebalance.csv") as f:
        results = {r[0]: r for r in list(csv.reader(f))[1:]}
    labels = [("requests", "Swap requests", NUM), ("completed", "Completed swaps", NUM),
              ("stockouts", "Stock-outs", NUM), ("revenue", "Revenue (quarter)", RS),
              ("active_drivers_end", "Active drivers at quarter end", NUM)]
    for i, (key, label, fmt) in enumerate(labels):
        r = mrow + 1 + i
        ww.cell(row=r, column=1, value=label).font = BODY
        ww.cell(row=r, column=2, value=int(results[key][1])).number_format = fmt
        ww.cell(row=r, column=3, value=int(results[key][2])).number_format = fmt
        ww.cell(row=r, column=4, value=f"=C{r}-B{r}").number_format = fmt
        ww.cell(row=r, column=5, value=f"=D{r}/B{r}").number_format = PCT
        for c in range(2, 6):
            ww.cell(row=r, column=c).font = BODY
    wi_first = mrow + 1

    # ------------------------------------------------------------- Dashboard
    wdash = wb.create_sheet("Dashboard", 1)
    wdash.cell(row=1, column=1, value="Battery-swap network, Jul-Sep 2026 (synthetic data)").font = TITLE
    header_row(wdash, 3, ["Metric", "Value"], [52, 18])
    stock_rows = f"Stations!$I$2:$I${n + 1}"
    kpis = [
        ("Swap requests", f"=SUM({col('G')})", NUM),
        ("Completed swaps", f"=SUM({col('H')})", NUM),
        ("Stock-out rate", f"=SUM({col('I')})/SUM({col('G')})", PCT),
        ("Revenue", f"=SUM({col('L')})", RS),
        ("Revenue lost to stock-outs", f"=SUM({col('M')})", RS),
        ("Stations at or above the high-utilisation threshold",
         f'=COUNTIF(Stations!$L$2:$L${n + 1},">="&{A["high"]})', NUM),
        ("Stations below the low-utilisation threshold",
         f'=COUNTIF(Stations!$L$2:$L${n + 1},"<"&{A["low"]})', NUM),
        ("Share of stock-outs at the 2 worst stations",
         f"=(LARGE({stock_rows},1)+LARGE({stock_rows},2))/SUM({stock_rows})", PCT),
        ("Share of stock-outs from 17:00 to 21:00", f"=SUM(Hours!$C$13:$C$16)/SUM(Hours!$C$2:$C${hl})", PCT),
        ("60-day retention, no early stock-outs", "=Retention!$C$2", PCT),
        ("60-day retention, 2+ early stock-outs", "=Retention!$C$4", PCT),
        ("What-if: change in stock-outs", f"='What-if'!$E${wi_first + 2}", PCT),
        ("What-if: extra revenue in the quarter", f"='What-if'!$D${wi_first + 3}", RS),
    ]
    for i, (label, formula, fmt) in enumerate(kpis):
        r = 4 + i
        wdash.cell(row=r, column=1, value=label).font = BODY
        cell = wdash.cell(row=r, column=2, value=formula)
        cell.font, cell.number_format = BOLD, fmt
        for c in (1, 2):
            wdash.cell(row=r, column=c).border = Border(bottom=THIN)

    chart1 = BarChart()
    chart1.type = "bar"
    chart1.title = "Utilisation by station (busiest first)"
    chart1.y_axis.title = "Utilisation"
    chart1.y_axis.numFmt = "0%"
    chart1.add_data(Reference(wsn, min_col=12, min_row=1, max_row=n + 1), titles_from_data=True)
    chart1.set_categories(Reference(wsn, min_col=1, min_row=2, max_row=n + 1))
    chart1.x_axis.scaling.orientation = "maxMin"
    chart1.legend = None
    chart1.gapWidth = 40
    chart1.y_axis.scaling.min = 0
    chart1.y_axis.scaling.max = 1
    chart1.height, chart1.width = 12, 16
    finish_chart(chart1)
    wdash.add_chart(chart1, "D3")

    chart2 = LineChart()
    chart2.title = "Requests and stock-outs by hour"
    chart2.y_axis.title = "Swaps in the quarter"
    chart2.add_data(Reference(wh, min_col=2, max_col=3, min_row=1, max_row=hl), titles_from_data=True)
    chart2.set_categories(Reference(wh, min_col=1, min_row=2, max_row=hl))
    for series in chart2.series:
        series.smooth = False
    chart2.height, chart2.width = 9, 16
    finish_chart(chart2)
    wdash.add_chart(chart2, "D28")

    chart3 = BarChart()
    chart3.title = "Still active 60 days after joining"
    chart3.y_axis.numFmt = "0%"
    chart3.x_axis.title = "Stock-outs in first 14 days"
    chart3.add_data(Reference(wr, min_col=3, min_row=1, max_row=len(r_rows) + 1), titles_from_data=True)
    chart3.set_categories(Reference(wr, min_col=1, min_row=2, max_row=len(r_rows) + 1))
    chart3.legend = None
    chart3.height, chart3.width = 8, 12
    finish_chart(chart3)
    wdash.add_chart(chart3, "A19")

    out = ROOT / "excel"
    out.mkdir(exist_ok=True)
    wb.save(out / "swap_network_dashboard.xlsx")
    con.close()
    print("saved excel/swap_network_dashboard.xlsx")


if __name__ == "__main__":
    main()
