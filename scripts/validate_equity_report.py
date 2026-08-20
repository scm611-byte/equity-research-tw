#!/usr/bin/env python3
"""
Equity Report Validator — 專屬台股財報分析報告的結構檢查

跟 deep-research 的 validate_report.py 不同：那支腳本是為一般研究報告寫的
（Introduction/Main Analysis/Synthesis/Limitations/Recommendations），套用在
equity-research-tw 產出的報告上，「Required Sections」一定會 FAIL——不是報告有問題，
是檢查項目對不上。這支腳本改用 templates/final_report_template.md 的實際章節結構檢查。

用法：
  python3 validate_equity_report.py --report [path]
"""

import argparse
import re
import sys
from pathlib import Path

REQUIRED_SECTIONS = [
    "Rating Summary",
    "Executive Summary",
    "Company Overview",
    "Market & Sector View",
    "Competitive Position",
    "Peer Comparison",
    "Financial Analysis",
    "Valuation",
    "Investment Thesis",
    "Key Risks",
    "資料完整性與查證紀錄",
    "Data Gaps / Caveats",
    "Bibliography",
]

PLACEHOLDER_PATTERNS = [
    r"\bTBD\b", r"\bTODO\b", r"內容過長省略", r"\.\.\.\(略\)", r"\[待補\]",
    r"\[\d+-\d+\]\s*其餘略",
]


def read_report(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def check_sections(text: str):
    missing = [s for s in REQUIRED_SECTIONS if s not in text]
    return missing


def check_placeholders(text: str):
    hits = []
    for pat in PLACEHOLDER_PATTERNS:
        if re.search(pat, text):
            hits.append(pat)
    return hits


def check_citation_bibliography_match(text: str):
    """正文引用編號集合，跟 Bibliography 條目編號集合是否一致（無缺漏、無多餘）"""
    body_split = text.split("## Bibliography")
    if len(body_split) < 2:
        return None, None, "找不到 '## Bibliography' 標題（注意：標題必須是這個字，不是 '## Sources'）"
    body, biblio = body_split[0], body_split[1]

    cited = set(int(n) for n in re.findall(r"\[(\d+)\]", body))
    biblio_entries = set(int(n) for n in re.findall(r"^\[(\d+)\]", biblio, re.MULTILINE))

    missing_in_biblio = cited - biblio_entries
    extra_in_biblio = biblio_entries - cited
    return missing_in_biblio, extra_in_biblio, None


def check_bibliography_urls(text: str):
    """每條 Bibliography 條目是否都附了真實 URL（http/https），不是只有文字來源名稱"""
    body_split = text.split("## Bibliography")
    if len(body_split) < 2:
        return []
    biblio_section = body_split[1].split("## ")[0]  # 到下一個 ## 標題前
    entries = re.findall(r"^\[(\d+)\][^\n]*", biblio_section, re.MULTILINE)
    no_url = []
    for entry_num_match in re.finditer(r"^\[(\d+)\](.*?)(?=^\[\d+\]|\Z)", biblio_section, re.MULTILINE | re.DOTALL):
        num, content = entry_num_match.group(1), entry_num_match.group(2)
        if not re.search(r"https?://", content):
            no_url.append(num)
    return no_url


def check_freshness_and_redteam(text: str):
    """Agent 2（時效稽核表，Evidence Curator Step 4）與 Agent 3（紅隊挑戰清單）的產出是否確實附入報告"""
    missing = []
    if "時效稽核表" not in text:
        missing.append("時效稽核表（Agent 2 Evidence Curator · Step 4 時效性掃描產出，應在「資料完整性與查證紀錄」章節）")
    if "紅隊挑戰清單" not in text:
        missing.append("紅隊挑戰清單（Agent 3 Red Team Reviewer 產出，應在「資料完整性與查證紀錄」章節）")
    return missing


def check_word_count(text: str):
    cjk = len(re.findall(r"[一-鿿]", text))
    latin = len(re.findall(r"[A-Za-z0-9]+", text))
    return cjk + latin


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    path = Path(args.report)
    if not path.exists():
        print(f"檔案不存在: {path}")
        sys.exit(1)

    text = read_report(path)
    errors = []
    warnings = []

    missing_sections = check_sections(text)
    if missing_sections:
        errors.append(f"缺少必要章節: {', '.join(missing_sections)}")

    placeholder_hits = check_placeholders(text)
    if placeholder_hits:
        errors.append(f"發現佔位符樣式: {placeholder_hits}")

    missing_biblio, extra_biblio, biblio_err = check_citation_bibliography_match(text)
    if biblio_err:
        errors.append(biblio_err)
    else:
        if missing_biblio:
            errors.append(f"正文引用了但 Bibliography 沒有對應條目: {sorted(missing_biblio)}")
        if extra_biblio:
            warnings.append(f"Bibliography 有但正文沒引用到的條目（非必然錯誤，但檢查一下）: {sorted(extra_biblio)}")

    no_url = check_bibliography_urls(text)
    if no_url:
        errors.append(f"以下 Bibliography 條目沒有附真實 URL，verify_citations.py 會判定為可疑: {no_url}")

    freshness_redteam_missing = check_freshness_and_redteam(text)
    if freshness_redteam_missing:
        errors.append(f"缺少 Agent 2／Agent 3 產出章節: {'; '.join(freshness_redteam_missing)}")

    word_count = check_word_count(text)

    print("=" * 60)
    print(f"VALIDATING EQUITY REPORT: {path.name}")
    print("=" * 60)
    print(f"約字數: {word_count}")
    print(f"章節檢查: {'PASS' if not missing_sections else 'FAIL'}")
    print(f"佔位符檢查: {'PASS' if not placeholder_hits else 'FAIL'}")
    print(f"引用/Bibliography 對應: {'PASS' if not (biblio_err or missing_biblio) else 'FAIL'}")
    print(f"Bibliography URL 完整性: {'PASS' if not no_url else 'FAIL'}")
    print(f"時效稽核表／紅隊挑戰清單: {'PASS' if not freshness_redteam_missing else 'FAIL'}")

    if word_count > 18000:
        warnings.append("字數超過 18,000，應已觸發（或應觸發）自動續寫機制，確認 continuation_state 是否正確清理")

    print()
    if errors:
        print(f"❌ ERRORS ({len(errors)}):")
        for e in errors:
            print(f"   • {e}")
    if warnings:
        print(f"⚠️  WARNINGS ({len(warnings)}):")
        for w in warnings:
            print(f"   • {w}")

    if not errors:
        print("\n✅ VALIDATION PASSED")
        sys.exit(0)
    else:
        print("\n❌ VALIDATION FAILED - 請修正上述錯誤後再交付")
        sys.exit(1)


if __name__ == "__main__":
    main()
