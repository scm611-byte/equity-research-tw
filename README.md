# equity-research-tw

台股上市櫃公司財報分析報告產生器 — Claude Code skill，4-Agent + S1~S7 架構。

![Equity Research TW architecture](architecture-diagram.svg)

核心原則：S1～S6 只產出結構化 Evidence，只有 S7 撰寫完整敘事報告；每個關鍵數字都要走過交叉驗證（FinMind + WebSearch 官方公告交叉確認），不接受單一來源的網頁摘要直接當數字；時效敏感數字（分析師目標價等）另外走 Agent 3 二次查證是否為最新版本；初稿完成後由 Agent 4 以全新 context 做對抗性複核，避免同一 context 自我審查的確認偏誤。完整架構圖見上方 SVG。

## 目錄結構

- `SKILL.md` — 統籌者主檔，定義完整執行流程
- `reference/data-researcher.md` — Agent 1 方法論（質化檢索 + 量化數據交叉驗證，含 FinMind dataset 使用注意事項）
- `reference/evidence-curator.md` — Agent 2 方法論（證據彙整、跨模組衝突偵測規則）
- `reference/freshness-agent.md` — Agent 3 方法論（時效敏感數字二次查證流程，時效稽核表格式）
- `reference/red-team-agent.md` — Agent 4 方法論（對抗性複核四類攻擊框架，紅隊挑戰清單格式）
- `reference/s7-synthesis.md` — S7 報告組裝、品質把關、Markdown 交付流程（含選配的 Word 轉換方式）
- `reference/handoffs/*.md` — S1~S6 六個模組的結構化輸出格式定義
- `templates/final_report_template.md` — 最終報告骨架
- `scripts/cross_validate_tw_data.py` — FinMind 資料抓取與數值交叉比對工具
- `scripts/validate_equity_report.py` — 財報分析報告專屬驗證腳本（章節完整性、引用/Bibliography 對應、URL 完整性、時效稽核表與紅隊清單是否存在）

## 使用方式

在 Claude Code 裡執行 `/equity-research-tw <股票代號或公司名稱>`，或以自然語言描述「幫我分析台積電(2330)的財報」觸發。

## 資料來源

- 質化資訊：WebSearch（產業新聞、法說會報導）
- 量化數據：[FinMind](https://finmind.github.io/)（免費 API，財務報表／資產負債表／現金流量表／月營收／股價／本益比）
- 官方仲裁：公開資訊觀測站（MOPS）人工核對（僅在交叉驗證出現分歧時觸發）

## 已知限制

- 交叉驗證主要依賴 FinMind + WebSearch 官方公告雙軌確認
- 財報資料庫（FinMind）可能落後公司實際法說會公告 1-2 季，需搭配 WebSearch 查證最新一季數字
- EV/EBITDA、FCF Yield 等指標需額外的 EBITDA 拆解資料，目前尚未內建自動計算

## 引用來源

來源：
Weizhena/Deep-Research-skills
具體用了什麼：
agents/web-search-agent.md + web-search-modules/（5個搜尋策略模組)，直接被 reference/data-researcher.md 引用，當作 Agent 1 的質化檢索引擎

來源：
199-biotechnologies/claude-deep-research-skill
具體用了什麼：
report-assembly.md（逐段寫檔手法）、continuation.md（18K字自動續寫機制）、quality-gates.md（anti-hallucination checklist）、scripts/verify_citations.py／evidence_store.py／citation_manager.py／verify_claim_support.py／source_evaluator.py——構成 S7 跟 Agent 2 Evidence Curator 的骨幹

來源：
awesome-claude-code-subagents/categories/10-research-analysis/
具體用了什麼：
competitive-analyst.md persona（已複製進 repo 的 reference/personas/）
