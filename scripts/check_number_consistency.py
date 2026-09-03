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
NUM = re.compile(r"(?<![\d,.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*(%|％|億元|億|元|倍|pp|個百分點)?")

# 這些章節本來就會並列多個版本或多家公司數字，屬於刻意揭露／合理並存，不列為衝突
EXEMPT_SECTIONS = ["資料完整性與查證紀錄", "時效稽核表", "紅隊挑戰清單",
                   "資料缺口與限制", "參考資料", "結論影響追蹤",
                   "同業比較", "競爭地位"]

# 期間標記：同一指標若分屬不同期間，數值不同屬正常
PERIOD = re.compile(r"(20\d{2}\s*年?(?:上半年|下半年|全年)?(?:第[一二三四]季)?|[1-4]H\d{2}|H[12]|Q[1-4]|20\d{2}Q[1-4]|TTM|近四季|單季|全年|上半年)")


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
    """回傳 {(metric, unit): {value: [context, ...]}}"""
    found = defaultdict(lambda: defaultdict(list))
    for m in METRICS:
        for hit in re.finditer(re.escape(m), text):
            seg = text[hit.end(): hit.end() + window]
            nm = NUM.search(seg)
            if not nm:
                continue
            val, unit = nm.group(1), nm.group(2) or ""
            # 過濾明顯不是數值的情形（年份、編號）
            plain = val.replace(",", "")
            try:
                f = float(plain)
            except ValueError:
                continue
            if unit == "" and (1900 < f < 2100):   # 像年份
                continue
            ctx = text[max(0, hit.start() - 30): hit.end() + window].replace("\n", " ")
            pm = PERIOD.findall(ctx)
            period = pm[0] if pm else "(未標期間)"
            found[(m, unit)][val].append((ctx.strip(), period))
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
    high, review = [], []
    for metric, unit, vals in issues:
        by_period = {}
        for v, items in vals.items():
            for _, per in items:
                by_period.setdefault(per, set()).add(v)
        clash = {p: vs for p, vs in by_period.items() if p != "(未標期間)" and len(vs) > 1}
        (high if clash else review).append((metric, unit, vals, clash))

    def dump(group, tag):
        for metric, unit, vals, clash in group:
            u = f"（單位：{unit}）" if unit else ""
            print(f"{tag} {metric}{u} — {len(vals)} 種數值")
            if clash:
                for per, vs in clash.items():
                    print(f"    ⚠ 同屬「{per}」卻有 {len(vs)} 個不同值：{'、'.join(sorted(vs))}{unit}")
            for v, items in sorted(vals.items(), key=lambda x: -len(x[1])):
                periods = sorted({p for _, p in items})
                print(f"    {v}{unit}  出現 {len(items)} 次  期間：{'、'.join(periods)}")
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
