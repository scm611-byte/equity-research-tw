# equity-research-tw

**台股上市櫃公司財報分析報告產生器 — Claude Code skill，3-Agent + S1~S7 架構。**

![Equity Research TW architecture](agent-research-flowchart.png)

核心原則：S1～S6 只產出結構化 Evidence，只有 S7 撰寫完整敘事報告；每個關鍵數字都要走過交叉驗證（FinMind + WebSearch 官方公告交叉確認），不接受單一來源的網頁摘要直接當數字；時效敏感數字（分析師目標價等）由 Agent 2 Evidence Curator 額外做二次查證是否為最新版本；初稿完成後由 Agent 3 Red Team Reviewer 以全新 context 做對抗性複核，避免同一 context 自我審查的確認偏誤。完整架構圖見上方 SVG。

**版本沿革**：原設計是 4-Agent（Evidence Curator 與 Freshness Auditor 分開），後來檢討發現這兩者雖然檢查性質不同（靜態一致 vs. 時效追新），但不像 Red Team Reviewer 那樣需要獨立 context 才能發揮作用——時效查證只是同一個 context 多做一輪搜尋，任何 context 確實執行都做得到。因此合併為一個 Agent、保留兩個內部步驟，架構從 4-Agent 簡化為 3-Agent，功能不變。詳細沿革記錄在 `reference/evidence-curator.md` 開頭。

## 功能特色與優勢

這個 skill 解決的核心問題：單一 LLM 一次性生成財報分析報告時，即使 prompt 寫得再仔細，仍難以在同一個生成過程裡，同時做到「查證每個數字」「發現數字已過時」「挑戰自己剛寫出的結論」——後者尤其需要獨立於生成過程之外的視角才有效。3-Agent 架構把這些檢查拆成獨立步驟。

### 對照實驗結果（8 家台股 × 4 家 LLM 評審，2026-09）

以 8 家 AI 供應鏈上市公司（台積電、鴻海、台達電、奇鋐、欣興、勤誠、台光電、川湖）為樣本，同一家公司分別由本 skill（Multi-Agent）與同條件的單一 LLM 提示詞（Single-Agent，見 `comparison/`）各產出一份報告，16 份報告交由 Claude、ChatGPT、Gemini、Manus 四個模型依同一套評分規則（`comparison/評分提示詞v2.txt`）獨立盲評，共 320 筆構面評分。

| 構面 | Multi-Agent | Single-Agent | 差距 |
|---|---|---|---|
| 分析深度 | 4.97 | 4.21 | **+0.76** |
| 完整性 | 4.97 | 4.88 | +0.09 |
| 邏輯連貫性 | 4.25 | 4.27 | −0.02 |
| 整體品質 | 4.12 | 4.14 | −0.02 |
| 正確性 | 3.90 | 3.66 | +0.24 |

**誠實的結論是：優勢並非全面性。** 分析深度是唯一穩定且顯著的領先（以三評審平均做 Wilcoxon 符號等級檢定，*p* = .008，8 家樣本方向全數一致）；完整性兩組都接近上限，代表「分析範圍完整」靠提示詞規範即可達成，不需要多代理人架構；邏輯連貫性與整體品質甚至略低於對照組，原因是查證與複核紀錄容易穿插進正文而影響閱讀（已於 2026-09 修正，見下）。

分數分布顯示另一項特徵：Multi-Agent 組未出現任何 2 分評價，3 分以下比例 5.8%（對照組 14.2%），總分標準差約為對照組一半。**架構的效益較多體現在「降低品質下限」，而非普遍拉高上限。**

以下逐項說明架構帶來的實際作用與已知弱點：

- **抓到「兩個來源一致但都過時」的陷阱，這是單一交叉驗證抓不到的**：Agent 2 Evidence Curator 的時效性掃描步驟專門查證分析師目標價、共識 EPS 等「時效敏感數字」是否已被更新版本取代，而不只是比對「來源之間是否一致」。實測案例：南亞科技報告曾查到瑞銀 2025 年 11 月的目標價（140 元），若未做時效二次查證會直接誤用這個已被基本面變化推翻的舊數字；聯發科報告則查到摩根士丹利的目標價存在多個時間點版本，該步驟主動標記「版本時效未完全確認」，選擇誠實揭露查無最新版本，而非捏造一個數字填滿表格。
- **對抗性複核真的會推翻結論，不只是潤飾措辭**：Agent 3 Red Team Reviewer 用全新 context（不知道報告是怎麼寫出來的）審查初稿，逐一嘗試反向論證、揪未解釋矛盾、抓過度自信的單一來源主張、做情境壓力測試。實測案例：南亞科技初稿原本評等為 BUY，紅隊複核指出 Bear/Base 情境的風險報酬本身不對稱、核心估值假設僅單一來源未交叉驗證，S7 依規則逐項回應後，評等實質下修為「中性偏多」——這不是格式補強，是紅隊複核真的動搖並修正了報告的核心判斷。
- **強制列出情境分析的具體假設，不接受「合理假設」帶過**：S5 Valuation Handoff 規定 WACC、成長率、本益比倍數等假設必須逐項附數字，這道結構性關卡讓「跳過情境分析、只列目標價彙整表」這種在時間壓力下容易發生的疏漏不會通過品質把關。
- **每份報告都附可稽核的查證軌跡，而非只有結論**：「資料完整性與查證紀錄」章節固定包含交叉驗證結果、時效稽核表、紅隊挑戰清單與逐項處理結果，讀者可以自行核實查證與複核是否真的發生過、抓到了什麼問題，而不是只能相信報告自稱「已驗證」。
- **架構本身也接受同樣的質疑標準**：4→3-Agent 的簡化不是縮編，是套用這個 skill 自己對報告要求的同一套標準——「有沒有實測證據支持、還是只是聽起來合理」——回頭檢視自己的設計後做的修正，見上方版本沿革。2026-09 依 4 家評審的失分理由又做了六項調整，其中包含移除一個從未被觸發的功能（18K 字自動續寫，8 份樣本觸發 0 次，唯一一次作動是額度耗盡時被誤用為逃生口、產出殘缺報告）。

## 已知弱點（依實測失分率排序）

| 構面 | 32 筆評分中未達滿分 | 主要失分原因 |
|---|---|---|
| **正確性** | **31 筆（97%）** | 時效／版本問題 48%、單一來源未交叉 42%、跨章節數值不一致 29% |
| 整體品質 | 23 筆（72%） | 流程用語滲入正文 43%、查證章節篇幅稀釋閱讀效率 17% |
| 邏輯連貫性 | 22 筆（69%） | 流程用語滲入正文 45%、跨章節數值不一致 41% |
| 完整性 | 1 筆（3%） | — |
| 分析深度 | 1 筆（3%） | — |

正確性是本 skill 最弱的一環，32 筆評分僅 1 筆滿分。針對上述失分原因，2026-09 已做的對應調整：

1. **時效稽核表改為揭露版本區間**，不再做「已確認為最新」的斷言——實測顯示唯一拿到正確性滿分的那份報告，做法正是把已知的版本分歧（EPS 15.49 vs 15.02、市占率 17.7%–24%）並列呈現，而非挑一個宣稱最新
2. **新增 `scripts/check_number_consistency.py`**，自動找出同一指標跨章節出現不同數值的位置
3. **「結論影響追蹤」移出投資論點正文**，改置於查證紀錄章節——問題不在用詞而在位置
4. **紅隊挑戰清單改表格化摘要**，將查證章節從全文 20.3% 壓縮至目標 12–15%

## 目錄結構

| 檔案 | 代理人／階段 | 目的 |
|---|---|---|
| `SKILL.md` | 統籌者（全流程） | 主檔，定義 Step 0～4 完整執行流程與架構總覽 |
| `reference/data-researcher.md` | Agent 1 · Data Researcher | 質化檢索 + 台股量化數據交叉驗證方法論，含 FinMind dataset 使用注意事項 |
| `reference/evidence-curator.md` | Agent 2 · Evidence Curator | 證據彙整、去重、跨模組衝突偵測（「代理人交鋒」，Step 1~3）＋ 時效性掃描（Step 4，原 Freshness Auditor 職責） |
| `reference/red-team-agent.md` | Agent 3 · Red Team Reviewer | 對抗性複核四類攻擊框架、紅隊挑戰清單格式 |
| `reference/s7-synthesis.md` | S7 · Synthesis | 報告組裝（漸進寫檔，每次 ≤5,000 字）、品質把關清單、Markdown 交付流程（含選配的 Word 轉換方式） |
| `reference/handoffs/*.md` | S1～S6 六個分析模組 | 各模組的結構化輸出格式定義（Source Notes 標籤前綴、欄位結構） |
| `reference/personas/competitive-analyst.md` | S2 · Competitive（選用） | 護城河評分等競爭分析方法論深度參考，僅在資訊不足時讀取 |
| `templates/final_report_template.md` | S7 · Synthesis | 最終報告骨架，含時效稽核表／紅隊挑戰清單／結論影響追蹤三個子章節位置 |
| `scripts/cross_validate_tw_data.py` | Agent 1 · Data Researcher | FinMind API 資料抓取與數值交叉比對工具 |
| `scripts/validate_equity_report.py` | S7 · 品質把關 | 財報分析報告專屬驗證腳本：章節完整性、佔位符、引用／參考資料對應、URL 完整性、時效稽核表與紅隊清單**是否有實質內容**（非僅標題存在）、讀者導向正文是否夾雜內部流程用語 |
| `scripts/check_number_consistency.py` | S7 · 品質把關 | 跨章節數值一致性檢查：找出同一指標出現多個不同數值的位置，分「高風險（同期間不同值）」與「待確認（期間不同）」兩級。不判斷何者正確，只攤開候選位置供逐一確認 |

## 使用方式

在 Claude Code 裡執行 `/equity-research-tw <股票代號或公司名稱>`，或以自然語言描述「幫我分析台積電(2330)的財報」觸發。

## 資料來源

- 質化資訊：WebSearch（產業新聞、法說會報導）
- 量化數據（主要）：[FinMind](https://finmind.github.io/)（免費 API，財務報表／資產負債表／現金流量表／月營收／股價／本益比）
- 量化數據（次要，選用）：[FinLab](https://ai.finlab.tw/)（需自行設定 API token）
- 官方仲裁：[TWSE OpenAPI](https://openapi.twse.com.tw/)（上市公司）／[TPEx OpenAPI](https://www.tpex.org.tw/openapi/)（上櫃公司）——免註冊、免 token 的官方申報財報結構化資料，優先於人工核對；找不到對應端點時才退回公開資訊觀測站（MOPS）網頁人工核對

## 已知限制

- 交叉驗證主要依賴 FinMind + WebSearch 官方公告雙軌確認，TWSE／TPEx OpenAPI 官方仲裁多數端點只回傳當期／前一日快照，不支援歷史區間查詢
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
report-assembly.md（逐段寫檔手法）、quality-gates.md（anti-hallucination checklist）、scripts/verify_citations.py／evidence_store.py／citation_manager.py／verify_claim_support.py／source_evaluator.py——構成 S7 跟 Agent 2 Evidence Curator 的骨幹

來源：
awesome-claude-code-subagents/categories/10-research-analysis/
具體用了什麼：
competitive-analyst.md persona（已複製進 repo 的 reference/personas/）
