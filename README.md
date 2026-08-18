# equity-research-tw

台股上市櫃公司財報分析報告產生器 — Claude Code skill，2-Agent + S1~S7 架構。

![Equity Research TW architecture](architecture-diagram.svg)

## 架構

```
使用者輸入 → 統籌者
                │
                ├─ Agent 1: Data Researcher（質化檢索 + 台股量化數據交叉驗證）
                │
                ├─ S1 Market → S2 Competitive → S3 Peer → S4 Financial → S5 Valuation → S6 Thesis/Risk
                │   （每個模組輸出結構化 Handoff，不寫成品段落）
                │
                ├─ Agent 2: Evidence Curator（彙整、去重、驗證數字與引用、跨模組衝突偵測）
                │
                └─ S7 Synthesis / Report（品質把關 → Markdown 輸出）
```

核心原則：S1～S6 只產出結構化 Evidence，只有 S7 撰寫完整敘事報告；每個關鍵數字都要走過交叉驗證（FinMind + WebSearch 官方公告交叉確認），不接受單一來源的網頁摘要直接當數字。

## 目錄結構

- `SKILL.md` — 統籌者主檔，定義完整執行流程
- `reference/data-researcher.md` — Agent 1 方法論（質化檢索 + 量化數據交叉驗證，含 FinMind dataset 使用注意事項）
- `reference/evidence-curator.md` — Agent 2 方法論（證據彙整、跨模組衝突偵測規則）
- `reference/s7-synthesis.md` — S7 報告組裝、品質把關、Markdown 交付流程（含選配的 Word 轉換方式）
- `reference/handoffs/*.md` — S1~S6 六個模組的結構化輸出格式定義
- `templates/final_report_template.md` — 最終報告骨架
- `scripts/cross_validate_tw_data.py` — FinMind 資料抓取與數值交叉比對工具
- `scripts/validate_equity_report.py` — 財報分析報告專屬驗證腳本（章節完整性、引用/Bibliography 對應、URL 完整性）

## 使用方式

在 Claude Code 裡執行 `/equity-research-tw <股票代號或公司名稱>`，或以自然語言描述「幫我分析台積電(2330)的財報」觸發。

## 資料來源

- 質化資訊：WebSearch（產業新聞、法說會報導）
- 量化數據：[FinMind](https://finmind.github.io/)（免費 API，財務報表／資產負債表／現金流量表／月營收／股價／本益比）
- 官方仲裁：公開資訊觀測站（MOPS）人工核對（僅在交叉驗證出現分歧時觸發）

## 已知限制

- FinLab 需另行設定 API token 才能作為第二量化來源；未設定時交叉驗證主要依賴 FinMind + WebSearch 官方公告雙軌確認
- 財報資料庫（FinMind）可能落後公司實際法說會公告 1-2 季，需搭配 WebSearch 查證最新一季數字
- EV/EBITDA、FCF Yield 等指標需額外的 EBITDA 拆解資料，目前尚未內建自動計算

## Development

本專案是台股財報分析多代理架構研究的一部分，比較多代理（multi-agent）與單一 LLM 提示詞在財報分析任務上的品質、可驗證性與資料時效性差異。
