#!/usr/bin/env python3
"""正式實驗統計分析腳本（依 00_研究設計/分析計畫.md 第四、五節）。

用法：python3 分析腳本.py <評分資料集.csv> <輸出資料夾> [--boot 10000] [--seed 20260917]

資料集格式（06_資料整理/_說明.md）：每列一份報告一位評審，欄位
  報告編號、公司、組別（Multi／Single）、批次、評審（A／B／C）、
  完整性、邏輯連貫性、分析深度、正確性、整體品質、評分時間
分數須為 1–5 之整數；缺值以空白表示，或該評審之列不存在。
一位評審對一份報告之評分，五構面皆有值方為「有效評分」。
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys
from fractions import Fraction
from itertools import combinations

import numpy as np
from scipy import stats

DIMS = ["完整性", "邏輯連貫性", "分析深度", "正確性", "整體品質"]
HYP = {d: f"H{i + 1}" for i, d in enumerate(DIMS)}
ARMS = ("Multi", "Single")
ALPHA = 0.05
DEFAULT_SEED = 20260917
DEFAULT_BOOT = 10000
ICC_ACCEPT_LOWER = 0.50


# ---------------------------------------------------------------- 讀取與檢核
def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_dataset(path):
    """回傳 (reports, ratings, raters)。
    reports: {報告編號: (公司, 組別)}
    ratings: {(報告編號, 評審): {構面: int}}，僅含有效評分
    """
    reports, ratings, raters = {}, {}, set()
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            rid, comp, arm, rater = (row["報告編號"].strip(), row["公司"].strip(),
                                     row["組別"].strip(), row["評審"].strip())
            if arm not in ARMS:
                raise ValueError(f"報告 {rid} 組別「{arm}」不是 {ARMS}")
            if rid in reports and reports[rid] != (comp, arm):
                raise ValueError(f"報告 {rid} 對應之公司或組別不一致")
            reports[rid] = (comp, arm)
            raters.add(rater)
            vals = [row.get(d, "").strip() for d in DIMS]
            if any(v == "" for v in vals):
                continue  # 任一構面缺值 → 非有效評分
            scores = {}
            for d, v in zip(DIMS, vals):
                if not v.isdigit() or not 1 <= int(v) <= 5:
                    raise ValueError(f"報告 {rid} 評審 {rater} 之 {d}「{v}」非 1–5 整數")
                scores[d] = int(v)
            if (rid, rater) in ratings:
                raise ValueError(f"報告 {rid} 評審 {rater} 重複出現")
            ratings[(rid, rater)] = scores
    by_comp = {}
    for rid, (comp, arm) in reports.items():
        by_comp.setdefault(comp, {})
        if arm in by_comp[comp]:
            raise ValueError(f"公司 {comp} 之 {arm} 組有兩份報告")
        by_comp[comp][arm] = rid
    return reports, ratings, sorted(raters), by_comp


# ---------------------------------------------------------------- 公司層級依變數（第五節第 3 點）
def company_differences(ratings, raters, by_comp):
    """回傳 (diffs, used, excluded)。
    diffs: {構面: [(公司, Fraction 差值 Multi−Single)]}
    used:  {公司: [評審]}；excluded: {公司: 原因}
    """
    diffs = {d: [] for d in DIMS}
    used, excluded = {}, {}
    for comp in sorted(by_comp):
        arms = by_comp[comp]
        if set(arms) != set(ARMS):
            excluded[comp] = "缺少一組報告"
            continue
        rm, rs = arms["Multi"], arms["Single"]
        ok = [r for r in raters if (rm, r) in ratings and (rs, r) in ratings]
        if len(ok) < 2:
            excluded[comp] = f"兩份報告皆有有效評分之評審僅 {len(ok)} 位（< 2）"
            continue
        used[comp] = ok
        for d in DIMS:
            sm = sum(ratings[(rm, r)][d] for r in ok)
            ss = sum(ratings[(rs, r)][d] for r in ok)
            diffs[d].append((comp, Fraction(sm - ss, len(ok))))
    return diffs, used, excluded


# ---------------------------------------------------------------- Wilcoxon（4.1）
def midranks(values):
    """values 為非負 Fraction；回傳平均秩次（float）。"""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def wilcoxon_exact(diffs):
    """diffs：Fraction 序列。排除零差值、平均秩次、完整列舉之雙尾精確 p。"""
    nz = [x for x in diffs if x != 0]
    n = len(nz)
    out = {"n_total": len(diffs), "n_zero": len(diffs) - n, "n": n,
           "n_pos": sum(1 for x in nz if x > 0), "n_neg": sum(1 for x in nz if x < 0)}
    if n == 0:
        out.update(W_plus=0.0, W_minus=0.0, p=1.0, r=0.0, note="無非零差值")
        return out
    ranks = np.array(midranks([abs(x) for x in nz]))
    pos = np.array([x > 0 for x in nz])
    w_plus, w_minus = float(ranks[pos].sum()), float(ranks[~pos].sum())
    expected = ranks.sum() / 2
    signs = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1).astype(bool)
    w_all = signs @ ranks
    dev_obs = abs(w_plus - expected)
    p = float(np.mean(np.abs(w_all - expected) >= dev_obs - 1e-9))
    out.update(W_plus=w_plus, W_minus=w_minus, p=min(1.0, p),
               r=(w_plus - w_minus) / (w_plus + w_minus), note="")
    return out


def rank_biserial(diffs):
    nz = [x for x in diffs if x != 0]
    if not nz:
        return 0.0
    ranks = np.array(midranks([abs(x) for x in nz]))
    pos = np.array([x > 0 for x in nz])
    wp, wm = ranks[pos].sum(), ranks[~pos].sum()
    return float((wp - wm) / (wp + wm))


def holm(pvals, alpha=ALPHA):
    """回傳 Holm 調整後 p 值（與輸入同序）與是否拒絕。"""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj, [a <= alpha for a in adj]


# ---------------------------------------------------------------- Bootstrap（4.2）
def bootstrap(diffs, n_boot, rng):
    vals = np.array([float(x) for x in diffs])
    n = len(vals)
    res = {}
    if n == 0:
        for key in ("mean", "median", "r"):
            res[key] = {"estimate": None, "ci": [None, None], "degenerate": True}
        return res
    idx = rng.integers(0, n, size=(n_boot, n))
    samples = vals[idx]
    fr = [Fraction(x) for x in diffs]
    boot_r = np.array([rank_biserial([fr[j] for j in row]) for row in idx])
    point = {"mean": float(vals.mean()), "median": float(np.median(vals)),
             "r": rank_biserial(fr)}
    series = {"mean": samples.mean(axis=1), "median": np.median(samples, axis=1), "r": boot_r}
    for key, arr in series.items():
        degenerate = bool(np.ptp(arr) == 0)
        lo, hi = (float(arr[0]), float(arr[0])) if degenerate else \
            (float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5)))
        res[key] = {"estimate": point[key], "ci": [lo, hi], "degenerate": degenerate}
    return res


# ---------------------------------------------------------------- ICC（4.3）
def koo_li(v):
    if v is None:
        return "不可估計"
    return "差" if v < 0.5 else "中等" if v < 0.75 else "良好" if v <= 0.90 else "極佳"


def icc_absolute(matrix):
    """matrix：n 份報告 × k 位評審。雙向模型、絕對一致性。
    回傳 ICC(A,1)、ICC(A,k) 與 95% CI（McGraw & Wong, 1996）。"""
    x = np.asarray(matrix, dtype=float)
    n, k = x.shape
    base = {"n": int(n), "k": int(k)}
    if n < 2 or k < 2:
        return {**base, "status": "不可估計（份數或評審數不足）", "single": None, "average": None}
    grand = x.mean()
    ss_total = ((x - grand) ** 2).sum()
    if ss_total == 0:
        return {**base, "status": "不可估計（總變異為 0）", "single": None, "average": None}
    ss_r = k * ((x.mean(axis=1) - grand) ** 2).sum()
    ss_c = n * ((x.mean(axis=0) - grand) ** 2).sum()
    ss_e = ss_total - ss_r - ss_c
    msr, msc = ss_r / (n - 1), ss_c / (k - 1)
    mse = ss_e / ((n - 1) * (k - 1))
    den1 = msr + (k - 1) * mse + k * (msc - mse) / n
    den_k = msr + (msc - mse) / n
    if den1 == 0 or den_k == 0:
        return {**base, "status": "不可估計（分母為 0）", "single": None, "average": None}
    icc1 = (msr - mse) / den1
    icck = (msr - mse) / den_k
    ci1 = [None, None]
    try:
        with np.errstate(divide="ignore", invalid="ignore"):
          a = k * icc1 / (n * (1 - icc1))
          b = 1 + k * icc1 * (n - 1) / (n * (1 - icc1))
          v = (a * msc + b * mse) ** 2 / ((a * msc) ** 2 / (k - 1) + (b * mse) ** 2 / ((n - 1) * (k - 1)))
          fl = stats.f.ppf(1 - ALPHA / 2, n - 1, v)
          fu = stats.f.ppf(1 - ALPHA / 2, v, n - 1)
          lo = n * (msr - fl * mse) / (fl * (k * msc + (k * n - k - n) * mse) + n * msr)
          hi = n * (fu * msr - mse) / (k * msc + (k * n - k - n) * mse + n * fu * msr)
          if all(map(math.isfinite, (lo, hi))):
              ci1 = [float(lo), float(hi)]
    except (ZeroDivisionError, FloatingPointError, ValueError):
        pass
    sb = (lambda c: None if c is None else k * c / (1 + (k - 1) * c))
    cik = [sb(c) for c in ci1] if None not in ci1 else [None, None]
    return {**base, "status": "ok",
            "single": {"icc": float(icc1), "ci": ci1, "koo_li": koo_li(icc1)},
            "average": {"icc": float(icck), "ci": cik, "koo_li": koo_li(icck),
                        "acceptable": (cik[0] is not None and cik[0] >= ICC_ACCEPT_LOWER)},
            "anova": {"MSR": msr, "MSC": msc, "MSE": mse}}


def reliability(reports, ratings, raters):
    complete = sorted(rid for rid in reports if all((rid, r) in ratings for r in raters))
    out = {"raters": raters, "n_reports_total": len(reports), "n_complete": len(complete), "dims": {}}
    for d in DIMS:
        mat = [[ratings[(rid, r)][d] for r in raters] for rid in complete]
        entry = {"overall": icc_absolute(mat) if mat else icc_absolute(np.zeros((0, len(raters))))}
        entry["exact_agreement_all"] = (float(np.mean([len(set(row)) == 1 for row in mat]))
                                        if mat else None)
        pairs = {}
        for i, j in combinations(range(len(raters)), 2):
            sub = [[row[i], row[j]] for row in mat]
            pairs[f"{raters[i]}-{raters[j]}"] = {
                "icc_A1": icc_absolute(sub) if sub else None,
                "exact_agreement": float(np.mean([a == b for a, b in sub])) if sub else None}
        entry["pairs"] = pairs
        entry["distribution"] = {r: {s: sum(1 for rid in complete if ratings[(rid, r)][d] == s)
                                     for s in range(1, 6)} for r in raters}
        out["dims"][d] = entry
    return out


# ---------------------------------------------------------------- 主程序
def analyze(csv_path, n_boot=DEFAULT_BOOT, seed=DEFAULT_SEED):
    reports, ratings, raters, by_comp = load_dataset(csv_path)
    diffs, used, excluded = company_differences(ratings, raters, by_comp)
    rng = np.random.default_rng(seed)
    tests = {}
    for d in DIMS:
        vals = [x for _, x in diffs[d]]
        w = wilcoxon_exact(vals)
        tests[d] = {"hypothesis": HYP[d], "wilcoxon": w,
                    "descriptive": {"mean": float(np.mean([float(x) for x in vals])) if vals else None,
                                    "median": float(np.median([float(x) for x in vals])) if vals else None},
                    "differences": {c: str(x) for c, x in diffs[d]},
                    "bootstrap": bootstrap(vals, n_boot, rng)}
    adj, rej = holm([tests[d]["wilcoxon"]["p"] for d in DIMS])
    for d, a, r in zip(DIMS, adj, rej):
        tests[d]["holm_p"], tests[d]["reject"] = a, r
    return {"dataset": os.path.abspath(csv_path), "dataset_sha256": sha256_of(csv_path),
            "script_sha256": sha256_of(__file__), "seed": seed, "n_boot": n_boot,
            "raters": raters, "companies_used": used, "companies_excluded": excluded,
            "tests": tests, "reliability": reliability(reports, ratings, raters)}


def fmt(v, nd=4):
    return "—" if v is None else f"{v:.{nd}f}"


def write_report(res, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "分析結果.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    L = ["# 統計分析輸出", "",
         f"- 資料集 SHA-256：`{res['dataset_sha256']}`",
         f"- 腳本 SHA-256：`{res['script_sha256']}`",
         f"- 亂數種子：{res['seed']}；bootstrap 次數：{res['n_boot']}",
         f"- 評審：{', '.join(res['raters'])}",
         f"- 納入公司：{len(res['companies_used'])} 家；排除：{len(res['companies_excluded'])} 家", ""]
    for c, why in res["companies_excluded"].items():
        L.append(f"  - 排除 {c}：{why}")
    partial = {c: r for c, r in res["companies_used"].items() if len(r) < len(res["raters"])}
    for c, r in partial.items():
        L.append(f"  - {c} 僅以評審 {', '.join(r)} 計算")
    L += ["", "## RQ1：Wilcoxon 精確檢定（Multi − Single）", "",
          "| 假設 | 構面 | n（零差值） | 正／負 | 差值平均 [95% CI] | 差值中位數 [95% CI] | W⁺ | p | Holm p | r [95% CI] | 拒絕 H₀ |",
          "|---|---|---|---|---|---|---:|---:|---:|---|:---:|"]
    for d in DIMS:
        t = res["tests"][d]; w = t["wilcoxon"]; b = t["bootstrap"]
        ci = lambda key: f"{fmt(b[key]['estimate'],3)} [{fmt(b[key]['ci'][0],3)}, {fmt(b[key]['ci'][1],3)}]" + \
            ("（退化）" if b[key]["degenerate"] and b[key]["estimate"] is not None else "")
        L.append(f"| {t['hypothesis']} | {d} | {w['n']}（{w['n_zero']}） | {w['n_pos']}／{w['n_neg']} | {ci('mean')} | "
                 f"{ci('median')} | {w['W_plus']:.1f} | {w['p']:.4f} | {t['holm_p']:.4f} | {ci('r')} | "
                 f"{'是' if t['reject'] else '否'} |" + (f" {w['note']}" if w["note"] else ""))
    rel = res["reliability"]
    L += ["", "## RQ2：ICC（評審視為固定、絕對一致性）", "",
          f"完整個案：{rel['n_complete']}／{rel['n_reports_total']} 份", "",
          "| 構面 | ICC(A,1) [95% CI] | ICC(A,k) [95% CI] | Koo & Li | 可接受（CI 下限 ≥ 0.50） | 完全一致率 |",
          "|---|---|---|---|:---:|---:|"]
    for d in DIMS:
        e = rel["dims"][d]; o = e["overall"]
        if o["status"] != "ok":
            L.append(f"| {d} | {o['status']} | — | 不可估計 | — | {fmt(e['exact_agreement_all'],3)} |")
            continue
        s, a = o["single"], o["average"]
        L.append(f"| {d} | {fmt(s['icc'],3)} [{fmt(s['ci'][0],3)}, {fmt(s['ci'][1],3)}] | "
                 f"{fmt(a['icc'],3)} [{fmt(a['ci'][0],3)}, {fmt(a['ci'][1],3)}]（k＝{o['k']}） | {a['koo_li']} | "
                 f"{'是' if a['acceptable'] else '未能確認'} | {fmt(e['exact_agreement_all'],3)} |")
    L += ["", "### 兩兩配對 ICC(A,1)", "", "| 構面 | 配對 | ICC(A,1) [95% CI] | 完全一致率 |", "|---|---|---|---:|"]
    for d in DIMS:
        for pair, pe in rel["dims"][d]["pairs"].items():
            o = pe["icc_A1"]
            txt = o["status"] if (o is None or o["status"] != "ok") else \
                f"{fmt(o['single']['icc'],3)} [{fmt(o['single']['ci'][0],3)}, {fmt(o['single']['ci'][1],3)}]"
            L.append(f"| {d} | {pair} | {txt} | {fmt(pe['exact_agreement'],3)} |")
    with open(os.path.join(out_dir, "分析結果.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv"); ap.add_argument("out_dir")
    ap.add_argument("--boot", type=int, default=DEFAULT_BOOT)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    a = ap.parse_args()
    res = analyze(a.csv, a.boot, a.seed)
    write_report(res, a.out_dir)
    print(f"資料集 SHA-256：{res['dataset_sha256']}\n腳本 SHA-256：{res['script_sha256']}\n輸出：{a.out_dir}")


if __name__ == "__main__":
    sys.exit(main())
