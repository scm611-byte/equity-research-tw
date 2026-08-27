# S7：Synthesis / Report

輸入：Agent 2 Evidence Curator 交出的合併 Evidence Pool（已完成靜態一致性查核與時效稽核，含衝突裁決記錄與時效稽核表）。這是整個流程裡**唯一**允許寫完整敘事報告的階段。

## Step 1：漸進式寫檔（移植自 deep-research skill 的 report-assembly.md）

不要一次生成整篇報告。用 Write/Edit 逐段寫入檔案，**每次呼叫 ≤2,000 字**：

1. 建立資料夾：使用者當前工作目錄下的 `outputs/{公司}_{代號}_{YYYYMMDD}/`
2. 依 `templates/final_report_template.md` 骨架，依序：評等摘要 → 執行摘要 → 公司概況 → 市場與產業展望（來自 S1）→ 競爭地位（S2）→ 同業比較（S3）→ 財務分析（S4）→ 估值分析（S5）→ 投資論點（S6，含代理人交鋒裁決結果）→ 主要風險 → 資料缺口與限制（含所有「未交叉驗證」項目）→ 參考資料
3. 每寫完一段，追記引用來源（沿用 Evidence Pool 的 source_id，最後統一編號）

## Step 2：18,000 字自動續寫（直接沿用 deep-research skill，門檻不變）

完整機制見 `~/.claude/skills/deep-research/reference/continuation.md`。摘要：
- 累計字數超過 18,000 字時，存續寫狀態檔（含已完成章節、字數統計、風格特徵、Evidence Pool 路徑）
- 用 Task 工具 spawn 一個 general-purpose agent，讀取狀態檔接續寫作
- 重複直到報告完成，最終 agent 負責跑品質檢查、清理狀態檔

## Step 2.5：資料完整性與查證紀錄（Data Integrity & Verification Log，實測後新增的必要章節）

這是跟單一提示詞生成的報告拉開差距最有感的一段，**必須寫進最終報告**，不是選配。內容包含：
1. 過程中攔截到的任何離譜數字（例如欄位誤用算出不合理的 ROE），寫出「錯在哪、怎麼發現、怎麼修正」
2. 任何資料分歧的揭露（本益比、資本支出等），不要只在資料缺口與限制提一句，要在這裡完整說明
3. 如果有機會跟其他獨立來源（例如另一份分析報告、另一個資料集）的數字做比對，把吻合或不吻合的結果寫出來——**吻合本身就是有價值的交叉驗證證據，不是「反正一樣就不用提」**
4. 統計一下正文引用數（[1]~[N]）與參考資料條目數是否一致，寫成一句可追溯率的總結
5. **Agent 2 Evidence Curator 產出的時效稽核表**（Step 4 時效性掃描的產出），原封不動附入，不得省略或僅摘要（見 reference/evidence-curator.md Step 4）
6. **Agent 3 Red Team Reviewer 產出的紅隊挑戰清單**，含每項最終處理結果（採納修改／反駁及理由），原封不動附入（見 Step 2.6）

## Step 2.6：Agent 3 — Red Team Review（初稿完成後、進入 Step 3 品質把關前執行）

完整機制見 `reference/red-team-agent.md`。摘要：
1. 初稿（含 Step 2.5 前四點）寫完後，用 Task 工具 spawn 一個全新 context 的 agent，只給它「初稿全文＋Evidence Pool（含時效稽核表）」，不給生成過程
2. 該 agent 依四類攻擊框架（反向論證測試／未解釋矛盾掃描／過度自信主張掃描／情境測試）輸出「紅隊挑戰清單」
3. 收到清單後逐項回應：挑戰成立 → 修改報告內容（含視情況調整評等或目標價區間）；不成立 → 在報告對應章節加明確反駁與理由；**不可略過任何一項、不可只在內部處理不呈現給讀者**。修改時**只寫改後的分析結論，不要把複核過程本身寫進正文**（例如不要寫「經Red Team複核後…」）——複核過程留給「資料完整性與查證紀錄」章節，正文讀起來要像乾淨定稿，不是工作稿；詳細示範見 `reference/red-team-agent.md`「修改時的寫作規範」一節
4. 把挑戰清單（含處理結果）補進 Step 2.5 的「資料完整性與查證紀錄」章節後，才進入 Step 3 品質把關

## Step 3：品質把關（融合 financial-research-lite 的 S7 checklist + deep-research 的 quality-gates.md）

逐項確認，任一項不過退回修正：
- [ ] 每個重要數字都有來源標註或明確揭露為估計值
- [ ] Historical／Estimate／Guidance／Consensus 四類數據明確區分，不混用
- [ ] 投資論點與評等跟 S1～S6 的證據一致（若 Evidence Curator 有交鋒裁決，最終評等要反映裁決結果）
- [ ] Market 與 Financial 章節沒有重複內容
- [ ] 估值假設全部明列（WACC、成長率、終值成長率）
- [ ] 「結論影響追蹤」兩行——**注意用詞**：寫法已從「未經跨模組交叉檢驗／經跨模組交叉檢驗後」改為對讀者更自然的措辭（避免「模組」「跨模組」這類系統內部用詞觸發正文流程用語洩漏檢查，見下方新增檢查項），照 `templates/final_report_template.md` 現有措辭填寫即可：
  - 若僅依單一分析構面（例如估值或成長動能）單獨判斷，可能得出的結論（即僅看 S5 估值單獨結論會給出的建議，但這句話本身寫進報告時不要出現「S5」字樣，改用「估值分析」等讀者看得懂的說法）
  - 綜合本報告全部分析構面後之最終判斷（即綜合所有模組與交鋒裁決後採用的建議，同樣不要在正文出現「模組」「交鋒裁決」等內部用詞），若與單一構面判斷相同也要寫「結論未變，因為：[理由]」，不可省略
- [ ] 時效敏感數字（分析師目標價、共識 EPS、市占率等）是否都走過 Agent 2 Evidence Curator 的 Step 4 時效性掃描，時效稽核表是否已附入「資料完整性與查證紀錄」章節；正文是否還殘留任何被稽核表標記為非最新版本的舊數字
- [ ] Agent 3 Red Team Reviewer 的挑戰清單是否已附入「資料完整性與查證紀錄」章節，且每一項都有明確處理結果（採納修改／反駁及理由），不可只有清單沒有處理結果。**已知失敗模式（2330 案例第三批財報，2026-08）**：曾出現標題寫著「### 紅隊挑戰清單」、底下卻只接一句「（待Agent 3獨立審查完成後填入...）」的空殼版本直接交卷，執行摘要還照樣寫「已綜合紅隊複核結果」——標題字串本身沒有缺，容易被粗略檢查誤判為完成。`validate_equity_report.py` 已強化為檢查標題後的內文長度與結構（是否有「挑戰1」或「未發現需列入挑戰的項目」字樣），但人工複查時也要打開該章節實際讀一遍內容，不能只看有沒有這個標題
- [ ] 參考資料完整，逐條列出，不用「[8-30] 其餘略」這種區間省略；**每條引用必須是獨立文章、附真實可點擊 URL，不要把好幾篇不同文章合併成一個編號**（2330 案例 v1 版本犯過這個錯，8 個編號其實混了 20 幾篇文章，v2 改成逐篇編號後 verify_citations.py 的驗證才有意義）
- [ ] 若有取得現金流量表資料，**預設要做 DCF**，不要因為「資料看起來不全」就直接放棄——先查 FinMind 是否有 `TaiwanStockCashFlowsStatement` 這類 dataset，很多時候資料其實存在，只是需要多查一個 dataset
- [ ] 分析師共識目標價章節是否存在（見 data-researcher.md 的 Consensus 小節），這是 S1~S6 原始設計裡的缺口，不能省略
- [ ] 無佔位符（TBD、TODO、「內容過長省略」）
- [ ] 讀者導向正文（評等摘要～主要風險、資料缺口與限制）沒有夾雜「Red Team」「代理人交鋒」「Agent 3」「跨模組交叉檢驗」「S6模組初判」這類內部生成/複核過程用語。**已知失敗模式（2308 案例，台達電，2026-08）**：紅隊複核明明有真的執行、內容也扎實，S7 卻習慣性把「經Red Team複核後…」「【Red Team複核後更新】」這類標記直接留在估值分析、投資論點等正文段落交卷，讀起來像帶審閱註記的工作稿而非乾淨定稿——這類過程細節該移入「資料完整性與查證紀錄」章節，正文只呈現改寫後的分析結論（例如把「經Red Team複核後，本益成長法權重下修」改寫成「本益成長法之關鍵輸入EPS來源時效未確認，估值權重下修」）。**唯一例外**：「結論影響追蹤」兩行對照（見上方 Step 3 前段）依規格本來就會用到「跨模組交叉檢驗」字樣，這不算洩漏。`validate_equity_report.py` 已新增此項自動檢查

可執行既有腳本輔助檢查：
```bash
python3 ~/.claude/skills/equity-research-tw/scripts/validate_equity_report.py --report [path]
python3 ~/.claude/skills/deep-research/scripts/verify_citations.py --report [path]
```
- `validate_equity_report.py` 是本 skill 專屬的驗證腳本（2330 案例後新增），檢查章節完整性（比對 `templates/final_report_template.md` 的實際結構，不是 deep-research 那套一般研究報告的章節）、佔位符、正文引用編號跟參考資料條目是否一一對應、每條參考資料是否都附真實 URL。**不要再用 deep-research 的 `validate_report.py`**——它的「Required Sections」是寫死給 Introduction／Main Analysis／Synthesis 那套用的，套在財報結構上一定 FAIL，是已知的誤判，2330 案例已經確認過這件事。
- `verify_citations.py` 只認 `## 參考資料` 這個標題（不是 `## Bibliography` 或 `## Sources`），且每條引用都要附真實可存取的 URL、不能把多篇文章合併成一個編號——2330 v1 版本 8 個編號其實混了 20 幾篇文章，verify_citations.py 因此只能整批判定「無法驗證」；v2 改成逐篇獨立編號（13 條）後，12/13 通過（僅 FinMind API 因為是需要參數的端點，HEAD 請求回 405，屬預期例外）

## Step 4：交付 Markdown

品質檢查全部通過後，Markdown 檔案本身就是最終交付物，不需要再轉檔：
1. 輸出檔名：`{公司}_{代號}_equity_research_{YYYYMMDD}.md`
2. 存放位置：`outputs/{公司}_{代號}_{YYYYMMDD}/` 資料夾內
3. 完成後回報使用者檔案路徑＋一段 200-400 字的執行摘要，不在對話裡整篇貼出報告全文

**若使用者另外要求 Word (.docx) 版本**（例如單次需要，不是預設行為）：實測（2330 案例）發現 `anthropic-skills:docx` skill 預期環境已有 npm `docx` 套件與 LibreOffice(`soffice`)，但這台機器上兩者都不存在（`node -e "require('docx')"` 報 MODULE_NOT_FOUND；`soffice` 不在 PATH）。財報分析報告是純散文＋條列（S1~S6 已把表格資訊轉寫成散文，S7 不會有 markdown 表格），直接用系統既有的 `pandoc` 轉換即可，不需要 docx-js：
```bash
pandoc report.md -f markdown -t docx --toc --toc-depth=2 -o output.docx
```
不要額外傳 `-M title=...`（Markdown 裡已經有一個 `#` 標題，會重複出現兩次）。轉換後用 `python3 -c "import docx; ..."` 檢查段落數與標題階層、用 `unzip -t` 確認 zip 完整性——這台機器沒有 `soffice`，無法做「轉 PDF 截圖看畫面」的最終視覺驗證，這是已知缺口，交付時要如實告知使用者。
