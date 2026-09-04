#!/usr/bin/env python3
"""
數字一致性檢查 — 找出同一指標在不同章節出現不同數值卻未說明原因的情形

實測背景（8 家台股樣本 × 4 家 LLM 評審，2026-09）：Multi-Agent 組正確性構面 32 筆評分
僅 1 筆滿分，失分原因中「跨章節同一指標數值不一致」佔 29%，且這類錯誤高度機械、
可程式化偵測。實際案例：
  - 鴻海：H1 EPS 正文寫 7.83、官方 7.84；營業利益率 3.72% 與 3.67% 並存於同一報告
  - 台達電：摘要寫淨利年增 86.3%、內文寫 EPS 年增 88.9%，未區分口徑
  - 勤誠：2025 全年營收三處寫 210.01 億，實際 220.01 億，且該數字被 DCF 引用
  - 川湖：宣稱目標價區間可回推自 60/40 加權公式，實算 10,567 對報告所載 12,000

本腳本不判斷「哪個數字才對」——那需要外部查證。它只負責把「同一指標名稱附近出現
多個不同數值」的位置全部列出來，交給人或 S7 逐一確認是口徑差異（需標註）還是錯誤（需修正）。

用法：
  python3 check_number_consistency.py --report [path]
  python3 check_number_consistency.py --report [path] --min-occurrences 2

已知殘留限制（2026-09，川湖 2059、勤誠 8210 測試批次實測後記錄，已修正四類、刻意不追殺的一類）：
已修正：參考文獻編號 [19] 誤判為數值、月份「8月」誤判為數值、累計加總敘事
（「累計110.96元，再增50.24元，累計161.2元」）誤判為同期矛盾、LTM 未被辨識為期間
標記導致誤貼「單季」標籤、期間標記抓成整段上下文第一個而非離數字最近的那個、
DCF／估值章節裡 Bear/Base/Bull 情境分析並列數值（例：「Bear情境（…2027-29成長率
10%…）；Bull情境（…2027-29成長率28%…）」）因同句提及同一年份被誤判為同期矛盾
（見 SCENARIO_HINTS）。
仍會殘留：公式／表格列裡「指標名稱)＝結果」這種寫法，「結果」有時會被誤判成該指標
本身的另一個數值（例：「14.16×15.21(LTM EPS)＝215.4元」，215.4 是算出來的股價不是
EPS，仍可能被誤抓）。這是刻意不修的取捨：唯一可靠的排除方式是「跳過緊接在＝號後面
的數字」，但這樣會連帶漏掉「毛利率＝24.8%」這種直接寫法的真實數值，兩害相權，選擇
保留少量誤報，而不是犧牲抓真錯誤的能力。
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

# 需要追蹤的指標關鍵詞。命中後往後抓一小段找數字。
METRICS = [
    "EPS", "每股盈餘", "營收", "毛利率", "營業利益率", "淨利率", "淨利",
    "目標價", "本益比", "股價淨值比", "ROE", "ROA", "自由現金流", "FCF",
    "資本支出", "市占率", "市佔率", "終值成長率", "WACC", "折現率",
]

# 抓數字：支援 1,234.5 / 12.3% / 1.23億 / 3,800元
# (?<![\d,.]) 確保不從逗號數字中間切入（否則 81,031 會被誤抓成 031）
# (?![\d]*\s*[月日]) 排除「8月」「15日」這類日期用數字，不是指標數值
NUM = re.compile(
    r"(?<![\d,.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?!\s*[月日])\s*(%|％|億元|億|元|倍|pp|個百分點)?"
)

# 「[19]」「[19][20]」這類參考文獻編號，數字上下文若緊貼方括號，一律排除
CITATION = re.compile(r"\[\s*\d+(?:\]\s*\[\s*\d+)*\s*\]")

# 累計/加總語境關鍵詞：句子裡出現這些詞時，多個數值多半是「A+B=C」的敘事關係，
# 不是同一期間的矛盾版本（例：「累計110.96元，7月再增50.24元，累計前七月161.2元」）
CUMULATIVE_HINTS = ["累計", "再增", "自結", "加計", "合計", "加上", "累加", "計入"]

# 情境分析語境關鍵詞：DCF／估值章節常見「Bear情境（…）；Bull情境（…）」並列寫法，
# 這些數值本來就「設計上就該不同」，不是矛盾版本。句子裡常同時提到同一年份
# （例：「Bear情境（…2027-29成長率10%…）；Bull情境（…2027-29成長率28%…）」），
# 導致期間標記都抓到「2027」而被誤判為同期矛盾。
SCENARIO_HINTS = ["Bear", "Base", "Bull", "悲觀情境", "樂觀情境", "保守情境",
                  "基準情境", "情境（", "情境(", "情境一", "情境二", "情境三"]

# 這些章節本來就會並列多個版本或多家公司數字，屬於刻意揭露／合理並存，不列為衝突
EXEMPT_SECTIONS = ["資料完整性與查證紀錄", "時效稽核表", "紅隊挑戰清單",
                   "資料缺口與限制", "參考資料", "結論影響追蹤",
                   "同業比較", "競爭地位"]

# 期間標記：同一指標若分屬不同期間，數值不同屬正常
PERIOD = re.compile(r"(20\d{2}\s*年?(?:上半年|下半年|全年)?(?:第[一二三四]季)?|[1-4]H\d{2}|H[12]|Q[1-4]|20\d{2}Q[1-4]|TTM|LTM|近四季|單季|全年|上半年)")


def split_sections(text):
    """回傳 [(section_title, body_text, start_line), ...]"""
    lines = text.split("\n")
    out, cur, buf, start = [], "(前言)", [], 1
    for i, ln in enumerate(lines, 1):
        if ln.startswith("## "):
            out.append((cur, "\n".join(buf), start))
            cur, buf, start = ln.lstrip("#").strip(), [], i
        else:
            buf.append(ln)
    out.append((cur, "\n".join(buf), start))
    return out


def is_exempt(title):
    return any(k in title for k in EXEMPT_SECTIONS)


def extract(text, window=40):
    """回傳 {(metric, unit): {value: [context, is_cumulative], ...}}"""
    # 先把所有引用括號位置標記出來，數字落在這個範圍內的一律不採用
    citation_spans = [(m.start(), m.end()) for m in CITATION.finditer(text)]

    def in_citation(pos):
        return any(s <= pos < e for s, e in citation_spans)

    found = defaultdict(lambda: defaultdict(list))
    for m in METRICS:
        for hit in re.finditer(re.escape(m), text):
            seg = text[hit.end(): hit.end() + window]
            for nm in NUM.finditer(seg):
                abs_pos = hit.end() + nm.start()
                if in_citation(abs_pos):
                    continue  # 跳過參考文獻編號，換下一個候選數字
                val, unit = nm.group(1), nm.group(2) or ""
                plain = val.replace(",", "")
                try:
                    f = float(plain)
                except ValueError:
                    continue
                if unit == "" and (1900 < f < 2100):   # 像年份
                    continue
                # 沒有單位、且是個位數/十位數的裸數字，多半是誤抓（月份、清單編號等），
                # 真正的指標數值幾乎不會以無單位的個位數呈現
                if unit == "" and f < 100:
                    continue
                break  # 找到第一個有效候選就停止，不繼續掃描 seg 內其他數字
            else:
                continue
            ctx = text[max(0, hit.start() - 30): hit.end() + window].replace("\n", " ")
            # 期間標記要抓「離這個數字最近」的那一個，不是整段上下文裡第一個出現的。
            # 一句話常常橫跨好幾個年份（「2022年X億，2023年因...降至Y億」），若用整段
            # ctx 找第一個年份，Y 會被誤貼上 2022 年的標籤。改成只在數字前方一小段（同一
            # 分句範圍，遇到「，」「。」「；」就不再往前找）裡找最近的期間標記。
            local_start_num = nm.end()  # nm 相對於 seg 的結束位置
            before_num = text[max(0, abs_pos - 20): abs_pos]
            cut = max((before_num.rfind(c) for c in "，。；"), default=-1)
            local = before_num[cut + 1:]
            pm_local = PERIOD.findall(local)
            if pm_local:
                period = pm_local[-1]
            else:
                pm = PERIOD.findall(ctx)
                period = pm[0] if pm else "(未標期間)"
            is_cum = any(k in ctx for k in CUMULATIVE_HINTS)
            is_scen = any(k in ctx for k in SCENARIO_HINTS)
            found[(m, unit)][val].append((ctx.strip(), period, is_cum, is_scen))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--min-occurrences", type=int, default=2,
                    help="同一指標出現幾種不同數值才視為需檢查（預設 2）")
    args = ap.parse_args()

    path = Path(args.report)
    if not path.exists():
        print(f"檔案不存在: {path}")
        sys.exit(1)
    text = path.read_text(encoding="utf-8")

    sections = [(t, b) for t, b, _ in split_sections(text) if not is_exempt(t)]
    body = "\n".join(b for _, b in sections)

    found = extract(body)
    issues = []
    for (metric, unit), vals in found.items():
        if len(vals) >= args.min_occurrences:
                issues.append((metric, unit, vals))

    print("=" * 66)
    print(f"數字一致性檢查: {path.name}")
    print("=" * 66)
    print(f"掃描章節數（已排除查證紀錄類）: {len(sections)}")
    print(f"追蹤指標數: {len(METRICS)}")
    print()

    if not issues:
        print("✅ 未發現同一指標出現多個不同數值")
        sys.exit(0)

    # 風險分級：同一指標＋同一期間卻出現不同數值 → 高風險（真正的矛盾）
    #           各數值分屬不同期間 → 待確認（多半是正常的期間差異）
    # 累計語境／情境分析語境豁免：若「同一期間、不同值」的那幾筆裡，任一筆的上下文含
    # 累計/再增等關鍵詞（CUMULATIVE_HINTS，A+B=C 加總敘事）或 Bear/Base/Bull 等情境
    # 關鍵詞（SCENARIO_HINTS，情境分析本來就該給不同數值），降級為待確認而非高風險。
    high, review = [], []
    for metric, unit, vals in issues:
        by_period = {}
        for v, items in vals.items():
            for _, per, is_cum, is_scen in items:
                by_period.setdefault(per, {}).setdefault(v, False)
                by_period[per][v] = by_period[per][v] or is_cum or is_scen

        clash = {}
        for p, vmap in by_period.items():
            if p == "(未標期間)" or len(vmap) <= 1:
                continue
            if any(vmap.values()):   # 這個期間內任一數值帶有累計語境提示 → 視為加總敘事，不算衝突
                continue
            clash[p] = set(vmap.keys())
        (high if clash else review).append((metric, unit, vals, clash))

    def dump(group, tag):
        for metric, unit, vals, clash in group:
            u = f"（單位：{unit}）" if unit else ""
            print(f"{tag} {metric}{u} — {len(vals)} 種數值")
            if clash:
                for per, vs in clash.items():
                    print(f"    ⚠ 同屬「{per}」卻有 {len(vs)} 個不同值：{'、'.join(sorted(vs))}{unit}")
            for v, items in sorted(vals.items(), key=lambda x: -len(x[1])):
                periods = sorted({p for _, p, _, _ in items})
                tags = []
                if any(c for _, _, c, _ in items):
                    tags.append("含累計語境")
                if any(s for _, _, _, s in items):
                    tags.append("含情境分析語境")
                cum = f"（{'、'.join(tags)}）" if tags else ""
                print(f"    {v}{unit}  出現 {len(items)} 次  期間：{'、'.join(periods)}{cum}")
                print(f"      例：…{items[0][0][:74]}…")
            print()

    print(f"高風險（同期間不同值）{len(high)} 項｜待確認（期間不同，多為正常）{len(review)} 項\n")
    if high:
        print("─" * 66)
        print("【高風險】同一指標在相同期間出現不同數值，極可能是錯誤或口徑未交代")
        print("─" * 66)
        dump(high, "●")
    if review:
        print("─" * 66)
        print("【待確認】各數值分屬不同期間或未標期間，多數為正常，仍請掃過一遍")
        print("─" * 66)
        dump(review, "○")

    print("註：本檢查只負責找出並列的不同數值，不判斷何者正確。")
    print("    合理情況（不同期間、不同公司、不同情境假設）請確認報告內已明確區分口徑。")
    sys.exit(1)


if __name__ == "__main__":
    main()
