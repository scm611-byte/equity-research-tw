#!/usr/bin/env python3
"""將第四章檢定分析轉為含公式之 Excel 活頁簿。

所有統計量皆以 Excel 公式計算；唯一的硬編數值為評分原始資料與 bootstrap 信賴區間
（numpy 亂數無法在 Excel 重現，取自凍結腳本之輸出 JSON，並於儲存格註記來源）。
用法：python3 建立第四章Excel.py <輸出.xlsx>
"""
import csv
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as CL

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "06_資料整理" / "評分資料集_v2_C改3.8Pro.csv"
MAIN_JSON = ROOT / "07_統計分析" / "_正式分析輸出_v2_C改3.8Pro" / "分析結果.json"
OUT = Path(sys.argv[1])

DIMS = ["完整性", "邏輯連貫性", "分析深度", "正確性", "整體品質"]
COMPANIES = ["勤誠", "台光電", "台達電", "欣興", "台積電", "奇鋐", "鴻海", "川湖", "緯穎", "信驊"]
RATERS = ["A", "B", "C"]
N_COMP = len(COMPANIES)

F = "Arial"
BLUE = Font(name=F, color="0000FF")
BLACK = Font(name=F)
GREEN = Font(name=F, color="008000")
BOLD = Font(name=F, bold=True)
TITLE = Font(name=F, bold=True, size=13)
HEAD_FILL = PatternFill("solid", fgColor="D9D9D9")
KEY_FILL = PatternFill("solid", fgColor="FFFF00")
thin = Side(style="thin", color="999999")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

wb = Workbook()


def put(ws, ref, value, font=BLACK, fmt=None, fill=None, align=CENTER, border=True):
    c = ws[ref]
    c.value = value
    c.font = font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    c.alignment = align
    if border:
        c.border = BOX
    return c


def head(ws, ref, text):
    return put(ws, ref, text, BOLD, fill=HEAD_FILL)


def title(ws, ref, text):
    c = ws[ref]
    c.value = text
    c.font = TITLE


def xref(sheet, ref):
    return f"'{sheet}'!{ref}"


# ============================================================ 原始評分
rows = list(csv.DictReader(open(DATA, encoding="utf-8-sig")))
ws = wb.active
ws.title = "原始評分"
cols = ["報告編號", "公司", "組別", "批次", "評審"] + DIMS
title(ws, "A1", "原始評分資料（60 筆＝20 份報告 × 3 位評審）")
ws["A2"] = f"來源：06_資料整理/{DATA.name}（SHA-256 21a469d3…，凍結紀錄第二十九、三十次）。藍字為原始輸入值。"
ws["A2"].font = Font(name=F, italic=True, size=9)
for j, c in enumerate(cols):
    head(ws, f"{CL(j + 1)}4", c)
R0 = 5
for i, r in enumerate(rows):
    for j, c in enumerate(cols):
        v = r[c]
        if c in DIMS or c == "批次":
            v = int(v)
        put(ws, f"{CL(j + 1)}{R0 + i}", v, BLUE)
RN = R0 + len(rows) - 1
for j, w in enumerate([10, 8, 8, 6, 6] + [10] * 5):
    ws.column_dimensions[CL(j + 1)].width = w
ws.freeze_panes = "A5"
DCOL = {d: CL(6 + i) for i, d in enumerate(DIMS)}  # F..J


def rng(sheet, col):
    return f"'{sheet}'!${col}${R0}:${col}${RN}"


# ============================================================ 重算版（4.4.1）
ws2 = wb.create_sheet("原始評分_重算版")
title(ws2, "A1", "逐項重算版資料（4.4.1 敏感度分析）")
ws2["A2"] = ("除黃底一格外，其餘皆以公式連結「原始評分」。黃底格：評審B 報告04 正確性，原表填 2，"
             "依評審自填之逐項扣分重算應為 3（來源：06_資料整理/v2_敏感度重算_差異清單_處數版.tsv）。")
ws2["A2"].font = Font(name=F, italic=True, size=9)
for j, c in enumerate(cols):
    head(ws2, f"{CL(j + 1)}4", c)
for i, r in enumerate(rows):
    for j, c in enumerate(cols):
        ref = f"{CL(j + 1)}{R0 + i}"
        if r["報告編號"] == "報告04" and r["評審"] == "B" and c == "正確性":
            cell = put(ws2, ref, 3, BLUE, fill=KEY_FILL)
            cell.comment = Comment("重算值：原表 2 分，查證紀錄表逐列扣分加總依公式應得 3 分。", "研究者")
        else:
            put(ws2, ref, f"='原始評分'!{ref}", GREEN)
for j, w in enumerate([10, 8, 8, 6, 6] + [10] * 5):
    ws2.column_dimensions[CL(j + 1)].width = w
ws2.freeze_panes = "A5"

# ============================================================ 公司層級差值
COMPS = [  # (名稱, 資料表, 納入評審旗標)
    ("主分析（三位評審 A＋B＋C）", "原始評分", (1, 1, 1)),
    ("敏感度：僅評審 A＋B", "原始評分", (1, 1, 0)),
    ("敏感度：排除評審 A（B＋C）", "原始評分", (0, 1, 1)),
    ("敏感度：逐項重算版（三位評審）", "原始評分_重算版", (1, 1, 1)),
]
wd = wb.create_sheet("公司差值")
title(wd, "A1", "公司層級平均分數與配對差值（Multi − Single）")
wd["A2"] = ("每家公司每構面之分數＝納入評審分數加總 ÷ 評審人數 k。差值以整數加總相減再除以 k，"
            "避免浮點誤差影響 Wilcoxon 同秩判定。評審旗標（黃底）可改為 0／1 以改變評審組成。")
wd["A2"].font = Font(name=F, italic=True, size=9)
BLOCK_H = N_COMP + 5
diff_ref = {}   # (comp_idx, dim) -> list of cell refs (公司順序)
avg_ref = {}    # (comp_idx, dim, arm) -> list of refs
k_ref = {}
for b, (name, sheet, flags) in enumerate(COMPS):
    top = 4 + b * BLOCK_H
    wd[f"A{top}"] = name
    wd[f"A{top}"].font = BOLD
    for t, (rt, fl) in enumerate(zip(RATERS, flags)):
        put(wd, f"{CL(3 + 2 * t)}{top}", f"納入評審{rt}", BOLD)
        put(wd, f"{CL(4 + 2 * t)}{top}", fl, BLUE, fill=KEY_FILL)
    put(wd, f"I{top}", "k", BOLD)
    fa, fb, fc = f"$D${top}", f"$F${top}", f"$H${top}"
    put(wd, f"J{top}", f"={fa}+{fb}+{fc}")
    k = f"$J${top}"
    k_ref[b] = f"'公司差值'!{k}"
    h1, h2 = top + 1, top + 2
    put(wd, f"A{h1}", "公司", BOLD, fill=HEAD_FILL)
    wd.merge_cells(f"A{h1}:A{h2}")
    for i, d in enumerate(DIMS):
        c0 = 2 + i * 5
        put(wd, f"{CL(c0)}{h1}", d, BOLD, fill=HEAD_FILL)
        wd.merge_cells(f"{CL(c0)}{h1}:{CL(c0 + 4)}{h1}")
        for j, lab in enumerate(["M 加總", "S 加總", "M 平均", "S 平均", "差值"]):
            head(wd, f"{CL(c0 + j)}{h2}", lab)
    for ci, comp in enumerate(COMPANIES):
        r = h2 + 1 + ci
        put(wd, f"A{r}", comp)
        for i, d in enumerate(DIMS):
            c0 = 2 + i * 5
            col = DCOL[d]

            def s(arm):
                parts = []
                for rt, f_ in zip(RATERS, (fa, fb, fc)):
                    parts.append(f"{f_}*SUMIFS({rng(sheet, col)},{rng(sheet, 'B')},$A{r},"
                                 f"{rng(sheet, 'C')},\"{arm}\",{rng(sheet, 'E')},\"{rt}\")")
                return "=" + "+".join(parts)
            put(wd, f"{CL(c0)}{r}", s("Multi"))
            put(wd, f"{CL(c0 + 1)}{r}", s("Single"))
            put(wd, f"{CL(c0 + 2)}{r}", f"={CL(c0)}{r}/{k}", fmt="0.000")
            put(wd, f"{CL(c0 + 3)}{r}", f"={CL(c0 + 1)}{r}/{k}", fmt="0.000")
            put(wd, f"{CL(c0 + 4)}{r}", f"=({CL(c0)}{r}-{CL(c0 + 1)}{r})/{k}", fmt="+0.000;-0.000;0")
            diff_ref.setdefault((b, d), []).append(f"'公司差值'!${CL(c0 + 4)}${r}")
            avg_ref.setdefault((b, d, "M"), []).append(f"'公司差值'!${CL(c0 + 2)}${r}")
            avg_ref.setdefault((b, d, "S"), []).append(f"'公司差值'!${CL(c0 + 3)}${r}")
wd.column_dimensions["A"].width = 10
for c in range(2, 27):
    wd.column_dimensions[CL(c)].width = 8.5

# ============================================================ Wilcoxon 精確檢定 + Holm
ww = wb.create_sheet("Wilcoxon檢定")
we = wb.create_sheet("精確分配列舉")
title(ww, "A1", "Wilcoxon 符號等級檢定（雙尾精確 p）與 Holm 校正")
ww["A2"] = ("零差值秩次記為 0；非零差值依絕對值給平均秩次。精確 p＝在「精確分配列舉」工作表列舉之 2^10＝1,024 種"
            "正負號組合中，|W⁺−E| ≥ |W⁺觀察值−E| 的比例（秩次為 0 的位置不影響分配，與凍結腳本只列舉非零差值之結果相同）。"
            "Holm：依 p 由小到大排序，調整後 p＝累積最大值 min(1,(m−序位+1)×p)。支持假設＝Holm p ≤ .05 且平均差 > 0。")
ww["A2"].font = Font(name=F, italic=True, size=9)
ww["A2"].alignment = LEFT
ww.merge_cells("A2:AL2")
ww.row_dimensions[2].height = 45

title(we, "A1", "精確分配列舉：10 個位置之 1,024 種正負號組合（1＝正、0＝負），及各檢定之 W⁺")
head(we, "A3", "組合編號")
for j in range(10):
    head(we, f"{CL(2 + j)}3", f"位置{j + 1}")
E0 = 4
for i in range(1024):
    r = E0 + i
    put(we, f"A{r}", i, border=False)
    for j in range(10):
        put(we, f"{CL(2 + j)}{r}", f"=MOD(INT($A{r}/2^{j}),2)", border=False)
EN = E0 + 1023
we.freeze_panes = "B4"

labels = (["假設", "構面"] + [f"d{i + 1}" for i in range(10)] + [f"秩{i + 1}" for i in range(10)]
          + ["非零 n", "＋", "＝", "−", "平均差", "W⁺", "W⁻", "E＝ΣR/2", "|W⁺−E|", "精確 p",
             "p 序位", "Holm p", "效果量 r", "結論"])
LC = {lab: 1 + i for i, lab in enumerate(labels)}
res = {}  # (b, d) -> dict of refs
enum_col = 12
for b, (name, sheet, flags) in enumerate(COMPS):
    top = 4 + b * 9
    ww[f"A{top}"] = name
    ww[f"A{top}"].font = BOLD
    ww[f"C{top}"] = "d1–d10 之公司順序：" + "、".join(COMPANIES)
    ww[f"C{top}"].font = Font(name=F, size=9, italic=True)
    for lab, c in LC.items():
        head(ww, f"{CL(c)}{top + 1}", lab)
    r_first, r_last = top + 2, top + 6
    for i, d in enumerate(DIMS):
        r = top + 2 + i
        dc = lambda j: CL(LC["d1"] + j)
        rc = lambda j: CL(LC["秩1"] + j)
        dr = f"${dc(0)}{r}:${dc(9)}{r}"
        rr = f"${rc(0)}{r}:${rc(9)}{r}"
        put(ww, f"A{r}", f"H{i + 1}")
        put(ww, f"B{r}", d)
        for j in range(10):
            put(ww, f"{dc(j)}{r}", f"={diff_ref[(b, d)][j]}", GREEN, fmt="0.000")
            put(ww, f"{rc(j)}{r}",
                f"=IF({dc(j)}{r}=0,0,SUMPRODUCT((ABS({dr})<ABS({dc(j)}{r}))*({dr}<>0))"
                f"+(SUMPRODUCT(--(ABS({dr})=ABS({dc(j)}{r})))+1)/2)", fmt="0.0")
        L = lambda lab: f"{CL(LC[lab])}{r}"
        put(ww, L("非零 n"), f"=SUMPRODUCT(--({dr}<>0))")
        put(ww, L("＋"), f"=SUMPRODUCT(--({dr}>0))")
        put(ww, L("＝"), f"=SUMPRODUCT(--({dr}=0))")
        put(ww, L("−"), f"=SUMPRODUCT(--({dr}<0))")
        put(ww, L("平均差"), f"=AVERAGE({dr})", fmt="+0.000;-0.000;0.000")
        put(ww, L("W⁺"), f"=SUMPRODUCT({rr}*({dr}>0))", fmt="0.0")
        put(ww, L("W⁻"), f"=SUMPRODUCT({rr}*({dr}<0))", fmt="0.0")
        put(ww, L("E＝ΣR/2"), f"=SUM({rr})/2", fmt="0.0")
        put(ww, L("|W⁺−E|"), f"=ABS({L('W⁺')}-{L('E＝ΣR/2')})", fmt="0.0")
        # 列舉欄：該檢定每一組合之 W⁺
        ec = CL(enum_col)
        head(we, f"{ec}3", f"W⁺｜{name[:6]}｜{d}")
        we.column_dimensions[ec].width = 14
        for e in range(1024):
            er = E0 + e
            put(we, f"{ec}{er}", f"=SUMPRODUCT($B{er}:$K{er},'Wilcoxon檢定'!{rr})", border=False)
        erng = f"'精確分配列舉'!${ec}${E0}:${ec}${EN}"
        put(ww, L("精確 p"),
            f"=IF({L('非零 n')}=0,1,MIN(1,SUMPRODUCT(--(ABS({erng}-{L('E＝ΣR/2')})>={L('|W⁺−E|')}-1E-9))/1024))",
            fmt="0.0000", fill=KEY_FILL)
        pc = CL(LC["精確 p"])
        oc = CL(LC["p 序位"])
        pr = f"${pc}${r_first}:${pc}${r_last}"
        orr = f"${oc}${r_first}:${oc}${r_last}"
        put(ww, L("p 序位"), f"=RANK({pc}{r},{pr},1)+SUMPRODUCT(--(${pc}${r_first}:{pc}{r}={pc}{r}))-1")
        put(ww, L("Holm p"), f"=MIN(1,SUMPRODUCT(MAX(({orr}<={oc}{r})*(5-{orr}+1)*{pr})))",
            fmt="0.0000", fill=KEY_FILL)
        put(ww, L("效果量 r"),
            f"=IF({L('W⁺')}+{L('W⁻')}=0,0,({L('W⁺')}-{L('W⁻')})/({L('W⁺')}+{L('W⁻')}))", fmt="0.000")
        put(ww, L("結論"), f"=IF(AND({L('Holm p')}<=0.05,{L('平均差')}>0),\"支持\",\"不支持\")")
        res[(b, d)] = {k_: f"'Wilcoxon檢定'!${CL(LC[k_])}${r}" for k_ in LC}
        enum_col += 1
ww.column_dimensions["A"].width = 6
ww.column_dimensions["B"].width = 11
for c in range(3, len(labels) + 1):
    ww.column_dimensions[CL(c)].width = 7.5
for lab in ["精確 p", "Holm p", "結論", "平均差"]:
    ww.column_dimensions[CL(LC[lab])].width = 9
ww.freeze_panes = "C4"

# ============================================================ 表10 描述統計
t10 = wb.create_sheet("表10描述統計")
title(t10, "A1", "表10　兩組報告五構面評分的描述性統計（三評審平均，n＝10）")
hd = ["構面", "Multi-Agent平均", "標準差", "中位數", "Single-Agent平均", "標準差", "中位數", "平均差"]
for j, h in enumerate(hd):
    head(t10, f"{CL(j + 1)}3", h)
for i, d in enumerate(DIMS + ["五構面總分"]):
    r = 4 + i
    put(t10, f"A{r}", d)
    for j, arm in enumerate(["M", "S"]):
        if d == "五構面總分":
            # 每家公司五構面平均之和
            terms = [",".join(avg_ref[(0, dd, arm)][ci] for dd in DIMS) for ci in range(N_COMP)]
            vals = ",".join(f"SUM({t})" for t in terms)
            arr = vals
        else:
            arr = ",".join(avg_ref[(0, d, arm)])
        base = 2 + j * 3
        put(t10, f"{CL(base)}{r}", f"=AVERAGE({arr})", fmt="0.00")
        put(t10, f"{CL(base + 1)}{r}", f"=STDEV({arr})", fmt="0.00")
        put(t10, f"{CL(base + 2)}{r}", f"=MEDIAN({arr})", fmt="0.00")
    put(t10, f"H{r}", f"=B{r}-E{r}", fmt="+0.00;−0.00;0.00")
t10["A11"] = "資料來源：本研究整理。標準差為樣本標準差（STDEV，分母 n−1）。總分為各公司五構面平均分數之和。"
t10["A11"].font = Font(name=F, size=9, italic=True)
t10.column_dimensions["A"].width = 12
for c in "BCDEFGH":
    t10.column_dimensions[c].width = 14

# ============================================================ 表11 主要檢定結果
boot = json.load(open(MAIN_JSON))["tests"]
t11 = wb.create_sheet("表11主要檢定")
title(t11, "A1", "表11　兩組報告品質的主要檢定結果（三位評審，n＝10）")
hd = ["假設", "構面", "＋", "＝", "−", "平均差", "平均差 CI 下限", "平均差 CI 上限", "W⁺", "精確 p",
      "Holm p", "效果量 r", "r CI 下限", "r CI 上限", "檢定結果"]
for j, h in enumerate(hd):
    head(t11, f"{CL(j + 1)}3", h)
for i, d in enumerate(DIMS):
    r = 4 + i
    R = res[(0, d)]
    put(t11, f"A{r}", f"={R['假設']}", GREEN)
    put(t11, f"B{r}", f"={R['構面']}", GREEN)
    for col, key in zip("CDE", ["＋", "＝", "−"]):
        put(t11, f"{col}{r}", f"={R[key]}", GREEN)
    put(t11, f"F{r}", f"={R['平均差']}", GREEN, fmt="+0.000;−0.000")
    b = boot[d]["bootstrap"]
    for col, v in zip("GH", b["mean"]["ci"]):
        c = put(t11, f"{col}{r}", v, BLUE, fmt="+0.00;−0.00;0.00")
    put(t11, f"I{r}", f"={R['W⁺']}", GREEN, fmt="0.0")
    put(t11, f"J{r}", f"={R['精確 p']}", GREEN, fmt=".000")
    put(t11, f"K{r}", f"={R['Holm p']}", GREEN, fmt=".000")
    put(t11, f"L{r}", f"={R['效果量 r']}", GREEN, fmt="0.000")
    for col, v in zip("MN", b["r"]["ci"]):
        put(t11, f"{col}{r}", v, BLUE, fmt="0.00;−0.00")
    put(t11, f"O{r}", f"={R['結論']}", GREEN)
t11["G4"].comment = Comment(
    "G:H 與 M:N 欄為 bootstrap 百分位信賴區間（以公司為單位有放回重抽 10,000 次，種子 20260917）。"
    "numpy 亂數產生器無法以 Excel 公式重現，故為硬編數值，取自凍結腳本輸出 "
    "07_統計分析/_正式分析輸出_v2_C改3.8Pro/分析結果.json。", "研究者")
t11["A10"] = ("資料來源：本研究整理。綠字為連結「Wilcoxon檢定」之公式；藍字 CI 為凍結腳本 bootstrap 輸出之硬編數值"
              "（見 G4 註解）。完整性與分析深度無反向公司，r 之 CI 退化為單點〔退化〕，不代表估計精確。")
t11["A10"].font = Font(name=F, size=9, italic=True)
for j, w in enumerate([6, 11, 5, 5, 5, 9, 9, 9, 7, 8, 8, 9, 9, 9, 9]):
    t11.column_dimensions[CL(j + 1)].width = w

# ============================================================ ICC
wm = wb.create_sheet("ICC矩陣")
title(wm, "A1", "ICC 計算矩陣：20 份報告 × 3 位評審（各構面）")
head(wm, "A3", "報告編號")
MC = {}
for i, d in enumerate(DIMS):
    c0 = 2 + i * 3
    put(wm, f"{CL(c0)}2", d, BOLD, fill=HEAD_FILL)
    wm.merge_cells(f"{CL(c0)}2:{CL(c0 + 2)}2")
    for t, rt in enumerate(RATERS):
        head(wm, f"{CL(c0 + t)}3", f"評審{rt}")
        MC[(d, rt)] = CL(c0 + t)
reports = sorted({r["報告編號"] for r in rows})
M0, MN = 4, 4 + len(reports) - 1
for i, rid in enumerate(reports):
    r = M0 + i
    put(wm, f"A{r}", rid, BLUE)
    for d in DIMS:
        for rt in RATERS:
            put(wm, f"{MC[(d, rt)]}{r}",
                f"=SUMIFS({rng('原始評分', DCOL[d])},{rng('原始評分', 'A')},$A{r},{rng('原始評分', 'E')},\"{rt}\")")
wm.column_dimensions["A"].width = 10

wi = wb.create_sheet("ICC計算")
title(wi, "A1", "ICC（雙向模型、絕對一致性；McGraw & Wong, 1996）")
wi["A2"] = ("F 分布分位數以 BETAINV 換算（F＝(d2/d1)·q/(1−q)，q＝BETAINV(0.975,d1/2,d2/2)），以支援非整數自由度 v；"
            "Excel 之 FINV 會截斷非整數自由度，故不採用。ICC(A,k) 之 CI 依 Spearman–Brown 由 ICC(A,1) 區間換算。")
wi["A2"].font = Font(name=F, size=9, italic=True)
wi["A2"].alignment = LEFT
wi.merge_cells("A2:U2")
wi.row_dimensions[2].height = 30
stats_rows = ["構面", "評審組合", "n", "k", "總平均", "SS總", "SS列（報告）", "SS行（評審）", "SS誤差",
              "MSR", "MSC", "MSE", "ICC(A,1)", "ICC(A,k)", "a", "b", "v", "F_L", "F_U",
              "ICC(A,1) CI 下限", "ICC(A,1) CI 上限", "ICC(A,k) CI 下限", "ICC(A,k) CI 上限",
              "Koo & Li（ICC(A,k)）", "達可接受門檻（ICC(A,k) CI 下限 ≥ 0.50）", "完全同分比例"]
SR = {s: 4 + i for i, s in enumerate(stats_rows)}
for s, r in SR.items():
    head(wi, f"A{r}", s)
    wi[f"A{r}"].alignment = LEFT
wi.column_dimensions["A"].width = 30
blocks = [(d, RATERS) for d in DIMS] + [(d, p) for d in DIMS for p in (["A", "B"], ["A", "C"], ["B", "C"])]
icc_ref = {}
for bi, (d, rs) in enumerate(blocks):
    c = CL(2 + bi)
    wi.column_dimensions[c].width = 11
    rgs = [f"'ICC矩陣'!${MC[(d, rt)]}${M0}:${MC[(d, rt)]}${MN}" for rt in rs]
    V = lambda s: f"{c}{SR[s]}"
    put(wi, V("構面"), d, BOLD)
    put(wi, V("評審組合"), "–".join(rs), BOLD)
    put(wi, V("n"), f"=COUNT({rgs[0]})")
    put(wi, V("k"), len(rs), BLUE)
    put(wi, V("總平均"), f"=AVERAGE({','.join(rgs)})", fmt="0.0000")
    put(wi, V("SS總"), f"=DEVSQ({','.join(rgs)})", fmt="0.0000")
    rowmean = "(" + "+".join(rgs) + f")/{V('k')}"
    put(wi, V("SS列（報告）"), f"={V('k')}*SUMPRODUCT(({rowmean}-{V('總平均')})^2)", fmt="0.0000")
    put(wi, V("SS行（評審）"), f"={V('n')}*(" + "+".join(f"(AVERAGE({g})-{V('總平均')})^2" for g in rgs) + ")",
        fmt="0.0000")
    put(wi, V("SS誤差"), f"={V('SS總')}-{V('SS列（報告）')}-{V('SS行（評審）')}", fmt="0.0000")
    n_, k_ = V("n"), V("k")
    put(wi, V("MSR"), f"={V('SS列（報告）')}/({n_}-1)", fmt="0.0000")
    put(wi, V("MSC"), f"={V('SS行（評審）')}/({k_}-1)", fmt="0.0000")
    put(wi, V("MSE"), f"={V('SS誤差')}/(({n_}-1)*({k_}-1))", fmt="0.0000")
    msr, msc, mse = V("MSR"), V("MSC"), V("MSE")
    put(wi, V("ICC(A,1)"), f"=({msr}-{mse})/({msr}+({k_}-1)*{mse}+{k_}*({msc}-{mse})/{n_})", fmt="0.000",
        fill=KEY_FILL)
    put(wi, V("ICC(A,k)"), f"=({msr}-{mse})/({msr}+({msc}-{mse})/{n_})", fmt="0.000", fill=KEY_FILL)
    i1 = V("ICC(A,1)")
    put(wi, V("a"), f"={k_}*{i1}/({n_}*(1-{i1}))", fmt="0.0000")
    put(wi, V("b"), f"=1+{k_}*{i1}*({n_}-1)/({n_}*(1-{i1}))", fmt="0.0000")
    a_, b_ = V("a"), V("b")
    put(wi, V("v"), f"=({a_}*{msc}+{b_}*{mse})^2/(({a_}*{msc})^2/({k_}-1)+({b_}*{mse})^2/(({n_}-1)*({k_}-1)))",
        fmt="0.0000")
    v_ = V("v")
    put(wi, V("F_L"), f"={v_}*BETAINV(0.975,({n_}-1)/2,{v_}/2)/(({n_}-1)*(1-BETAINV(0.975,({n_}-1)/2,{v_}/2)))",
        fmt="0.0000")
    put(wi, V("F_U"), f"=({n_}-1)*BETAINV(0.975,{v_}/2,({n_}-1)/2)/({v_}*(1-BETAINV(0.975,{v_}/2,({n_}-1)/2)))",
        fmt="0.0000")
    fl, fu = V("F_L"), V("F_U")
    put(wi, V("ICC(A,1) CI 下限"),
        f"={n_}*({msr}-{fl}*{mse})/({fl}*({k_}*{msc}+({k_}*{n_}-{k_}-{n_})*{mse})+{n_}*{msr})", fmt="0.000")
    put(wi, V("ICC(A,1) CI 上限"),
        f"={n_}*({fu}*{msr}-{mse})/({k_}*{msc}+({k_}*{n_}-{k_}-{n_})*{mse}+{n_}*{fu}*{msr})", fmt="0.000")
    lo, hi = V("ICC(A,1) CI 下限"), V("ICC(A,1) CI 上限")
    put(wi, V("ICC(A,k) CI 下限"), f"={k_}*{lo}/(1+({k_}-1)*{lo})", fmt="0.000")
    put(wi, V("ICC(A,k) CI 上限"), f"={k_}*{hi}/(1+({k_}-1)*{hi})", fmt="0.000")
    ik = V("ICC(A,k)")
    put(wi, V("Koo & Li（ICC(A,k)）"),
        f"=IF({ik}<0.5,\"差\",IF({ik}<0.75,\"中等\",IF({ik}<=0.9,\"良好\",\"優良\")))")
    put(wi, V("達可接受門檻（ICC(A,k) CI 下限 ≥ 0.50）"), f"=IF({V('ICC(A,k) CI 下限')}>=0.5,\"是\",\"否\")")
    if len(rs) == 3:
        agree = f"=SUMPRODUCT(({rgs[0]}={rgs[1]})*({rgs[1]}={rgs[2]}))/{n_}"
    else:
        agree = f"=SUMPRODUCT(--({rgs[0]}={rgs[1]}))/{n_}"
    put(wi, V("完全同分比例"), agree, fmt="0.0%")
    icc_ref[(d, "".join(rs))] = {s: f"'ICC計算'!${c}${SR[s]}" for s in stats_rows}
wi.freeze_panes = "B4"

# 表12
t12 = wb.create_sheet("表12-13信度")
title(t12, "A1", "表12　評審間信度（20 份報告、3 位評審，絕對一致性）")
hd = ["構面", "ICC(A,1)", "CI 下限", "CI 上限", "ICC(A,3)", "CI 下限", "CI 上限", "判讀", "是否達可接受門檻",
      "三位完全同分"]
for j, h in enumerate(hd):
    head(t12, f"{CL(j + 1)}3", h)
for i, d in enumerate(DIMS):
    r = 4 + i
    I = icc_ref[(d, "ABC")]
    put(t12, f"A{r}", d)
    for col, s, fm in [("B", "ICC(A,1)", "0.000"), ("C", "ICC(A,1) CI 下限", "0.000"),
                       ("D", "ICC(A,1) CI 上限", "0.000"), ("E", "ICC(A,k)", "0.000"),
                       ("F", "ICC(A,k) CI 下限", "0.000"), ("G", "ICC(A,k) CI 上限", "0.000"),
                       ("H", "Koo & Li（ICC(A,k)）", None), ("I", "達可接受門檻（ICC(A,k) CI 下限 ≥ 0.50）", None),
                       ("J", "完全同分比例", "0.0%")]:
        put(t12, f"{col}{r}", f"={I[s]}", GREEN, fmt=fm)
t12["A9"] = "資料來源：本研究整理。判讀依 Koo 與 Li（2016）之區間，以 ICC(A,3) 點估計為準；可接受門檻為「95% 信賴區間下限 ≥ 0.50」。"
t12["A9"].font = Font(name=F, size=9, italic=True)

title(t12, "A11", "表13　兩兩配對之 ICC(A,1)（附 95% CI 與完全同分比例）")
hd = ["構面"] + [f"{p} {s}" for p in ("A–B", "A–C", "B–C") for s in ("ICC(A,1)", "CI 下限", "CI 上限", "完全同分")]
for j, h in enumerate(hd):
    head(t12, f"{CL(j + 1)}13", h)
for i, d in enumerate(DIMS):
    r = 14 + i
    put(t12, f"A{r}", d)
    for pi, p in enumerate(("AB", "AC", "BC")):
        I = icc_ref[(d, p)]
        for si, (s, fm) in enumerate([("ICC(A,1)", "0.000"), ("ICC(A,1) CI 下限", "0.000"),
                                      ("ICC(A,1) CI 上限", "0.000"), ("完全同分比例", "0.0%")]):
            put(t12, f"{CL(2 + pi * 4 + si)}{r}", f"={I[s]}", GREEN, fmt=fm)
t12["A19"] = "資料來源：本研究整理。A–B 欄即附錄表21「評審A、B兩位」之 ICC(A,1) 與信賴區間。"
t12["A19"].font = Font(name=F, size=9, italic=True)
t12.column_dimensions["A"].width = 12
for c in range(2, 14):
    t12.column_dimensions[CL(c)].width = 10

# ============================================================ 表14、表15、分布
t14 = wb.create_sheet("表14-15評分分布")
title(t14, "A1", "表14　各構面滿分比例（每構面 60 筆評分）及附錄表20 分數分布")
hd = ["構面", "1分", "2分", "3分", "4分", "5分", "合計", "給5分的比例"]
for j, h in enumerate(hd):
    head(t14, f"{CL(j + 1)}3", h)
for i, d in enumerate(DIMS):
    r = 4 + i
    put(t14, f"A{r}", d)
    for s in range(1, 6):
        put(t14, f"{CL(1 + s)}{r}", f"=COUNTIF({rng('原始評分', DCOL[d])},{s})")
    put(t14, f"G{r}", f"=SUM(B{r}:F{r})")
    put(t14, f"H{r}", f"=F{r}/G{r}", fmt="0.0%")
all5 = "+".join(f"COUNTIFS({rng('原始評分', DCOL[d])},5,{rng('原始評分', 'C')},\"{{arm}}\")" for d in DIMS)
alln = "+".join(f"COUNTIFS({rng('原始評分', 'C')},\"{{arm}}\")" for _ in DIMS)
put(t14, "A10", "五構面合計滿分比例：Multi-Agent", BOLD, align=LEFT)
put(t14, "H10", "=(" + all5.format(arm="Multi") + ")/(" + alln.format(arm="Multi") + ")", fmt="0.0%")
put(t14, "A11", "五構面合計滿分比例：Single-Agent", BOLD, align=LEFT)
put(t14, "H11", "=(" + all5.format(arm="Single") + ")/(" + alln.format(arm="Single") + ")", fmt="0.0%")

title(t14, "A14", "表15　各評審於各構面的平均給分（每格 20 筆）")
hd = ["構面", "評審A", "評審B", "評審C", "最大差距"]
for j, h in enumerate(hd):
    head(t14, f"{CL(j + 1)}16", h)
for i, d in enumerate(DIMS):
    r = 17 + i
    put(t14, f"A{r}", d)
    for t, rt in enumerate(RATERS):
        put(t14, f"{CL(2 + t)}{r}", f"=AVERAGEIFS({rng('原始評分', DCOL[d])},{rng('原始評分', 'E')},\"{rt}\")",
            fmt="0.00")
    put(t14, f"E{r}", f"=MAX(B{r}:D{r})-MIN(B{r}:D{r})", fmt="0.00")
put(t14, "A22", "整體平均（五構面）", BOLD)
for t in range(3):
    col = CL(2 + t)
    put(t14, f"{col}22", f"=AVERAGE({col}17:{col}21)", fmt="0.00")
put(t14, "A23", "Multi 總分 − Single 總分（平均）", BOLD, align=LEFT)
for t, rt in enumerate(RATERS):
    sm = "+".join(f"SUMIFS({rng('原始評分', DCOL[d])},{rng('原始評分', 'C')},\"Multi\",{rng('原始評分', 'E')},\"{rt}\")"
                  for d in DIMS)
    ss = sm.replace('"Multi"', '"Single"')
    put(t14, f"{CL(2 + t)}23", f"=(({sm})-({ss}))/{N_COMP}", fmt="0.00")
t14["A24"] = "資料來源：本研究整理。第22列對應 4.3 節「三位評審的整體平均分數 3.93、3.94、4.47」；第23列對應「平均差 1.50、1.80、3.30」。"
t14["A24"].font = Font(name=F, size=9, italic=True)
t14.column_dimensions["A"].width = 30
for c in "BCDEFGH":
    t14.column_dimensions[c].width = 11

# ============================================================ 表16-17 評審組成對照
t17 = wb.create_sheet("表16-17評審組成")
title(t17, "A1", "表16／表17　不同評審組成之 RQ1 對照；另附 4.4.1 逐項重算版")
hd = ["構面"]
for b, (name, _, _) in enumerate(COMPS):
    hd += [f"{name}｜平均差", "＋／＝／−", "精確 p", "Holm p", "結論"]
for j, h in enumerate(hd):
    head(t17, f"{CL(j + 1)}3", h)
    t17.column_dimensions[CL(j + 1)].width = 10 if j else 12
t17.row_dimensions[3].height = 60
for i, d in enumerate(DIMS):
    r = 4 + i
    put(t17, f"A{r}", d)
    for b in range(len(COMPS)):
        R = res[(b, d)]
        c0 = 2 + b * 5
        put(t17, f"{CL(c0)}{r}", f"={R['平均差']}", GREEN, fmt="+0.000;−0.000")
        put(t17, f"{CL(c0 + 1)}{r}", f"={R['＋']}&\"／\"&{R['＝']}&\"／\"&{R['−']}", GREEN)
        put(t17, f"{CL(c0 + 2)}{r}", f"={R['精確 p']}", GREEN, fmt=".000")
        put(t17, f"{CL(c0 + 3)}{r}", f"={R['Holm p']}", GREEN, fmt=".000")
        put(t17, f"{CL(c0 + 4)}{r}", f"={R['結論']}", GREEN)
t17["A10"] = ("資料來源：本研究整理。平均差為 Multi-Agent 減 Single-Agent，Holm p 為校正後 p 值。"
              "評審組成由「公司差值」工作表各區塊之評審旗標決定；逐項重算版使用「原始評分_重算版」資料。")
t17["A10"].font = Font(name=F, size=9, italic=True)

# ============================================================ 說明（置於第一頁）
wr = wb.create_sheet("說明", 0)
title(wr, "A1", "第四章檢定分析（含計算公式）")
lines = [
    "本活頁簿以 Excel 公式重現論文第四章之統計結果；修改「原始評分」任一分數，所有表格會自動重算。",
    "",
    "工作表",
    "  原始評分：60 筆評分（藍字為輸入值）",
    "  原始評分_重算版：4.4.1 逐項重算之敏感度資料（僅一格不同，黃底）",
    "  公司差值：公司層級平均與配對差值；四個區塊對應主分析、僅 A＋B、排除 A（B＋C）、逐項重算版",
    "  Wilcoxon檢定：秩次、W⁺、雙尾精確 p、Holm 校正、效果量 r、假設結論",
    "  精確分配列舉：1,024 種正負號組合之 W⁺ 分配（供精確 p 計算）",
    "  表10描述統計、表11主要檢定、表12-13信度、表14-15評分分布、表16-17評審組成：論文表格",
    "  ICC矩陣、ICC計算：ICC(A,1)、ICC(A,k)、F 分布信賴區間之逐步計算",
    "",
    "顏色",
    "  藍字＝硬編輸入值；黑字＝公式；綠字＝連結其他工作表之公式；黃底＝關鍵結果或可調整參數",
    "",
    "硬編數值說明",
    "  1. 原始評分：06_資料整理/評分資料集_v2_C改3.8Pro.csv",
    "  2. 表11 之 bootstrap 信賴區間（平均差與 r）：numpy 亂數（種子 20260917、10,000 次）無法以 Excel 公式重現，"
    "取自 07_統計分析/_正式分析輸出_v2_C改3.8Pro/分析結果.json",
    "  3. 重算版之一格：評審B 報告04 正確性 2→3（06_資料整理/v2_敏感度重算_差異清單_處數版.tsv）",
    "",
    "方法對應凍結腳本 07_統計分析/分析腳本.py：零差值排除於秩次、平均秩次、完整列舉雙尾精確 p、Holm 校正、"
    "等級雙序列相關、雙向混合效果絕對一致性 ICC（McGraw & Wong, 1996）與 Spearman–Brown 換算之 ICC(A,k) 區間。",
    "本檔為論文結果之對照與展示用，正式結果以凍結腳本輸出為準。",
]
for i, t in enumerate(lines):
    c = wr[f"A{3 + i}"]
    c.value = t
    c.font = BOLD if t in ("工作表", "顏色", "硬編數值說明") else BLACK
wr.column_dimensions["A"].width = 120
for ws_ in wb.worksheets:
    ws_.sheet_view.zoomScale = 100
wb.save(OUT)
print("saved", OUT)
