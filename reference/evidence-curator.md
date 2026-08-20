# Agent 2：Evidence Curator

S1～S6 全部完成後才啟動。負責把六份 Handoff 彙整成一個乾淨、可追溯、已解決衝突的 Evidence Pool，交給 S7。**不做新的產業判斷，只做彙整、驗證、裁決記錄。**

## Step 1：彙整 Evidence Pool

把六份 Handoff 的 Source Notes（`[MKT-x]` `[COMP-x]` `[PEER-x]` `[FIN-x]` `[VAL-x]` `[THESIS-x]`）彙整成一份清單。可借用既有的證據儲存工具：

```bash
python3 ~/.claude/skills/deep-research/scripts/citation_manager.py init-run --out-dir [本次案件資料夾] --query "[公司] 財報分析" --mode standard
python3 ~/.claude/skills/deep-research/scripts/citation_manager.py register-source --json '{...}' --dir [本次案件資料夾]
```

去重規則：同一個來源（同一份財報、同一則新聞）在不同模組被引用時，合併成同一個 source_id，避免 Bibliography 出現重複條目。

## Step 2：數字驗證（擴充既有工具，不只驗證文字引用）

既有的 `~/.claude/skills/deep-research/scripts/verify_claim_support.py` 與 `source_evaluator.py` 是設計給「文字 claim」用的。在這裡擴充驗證範圍到數字：

1. 掃描六份 Handoff 裡所有標「單一來源，未交叉驗證」的數字 → 逐項評估是否為報告的關鍵數字（會被 S5 估值或 S6 論點引用）。若是關鍵數字但未交叉驗證，**退回給對應的 S 模組補做交叉驗證**，不要讓它直接流入 S7。
2. 掃描標「FinMind+finlab 不一致，已用 TWSE/TPEx OpenAPI 或 MOPS 仲裁」的項目 → 確認 Handoff 裡有記下三個數字（FinMind／finlab／官方仲裁來源）與最終採用值，缺記錄的視為未完成驗證，退回。
3. 對於 S5 估值裡的假設（WACC、成長率等）→ 檢查是否每一項都有明列數值（不接受「合理假設」這種沒有數字的寫法）。

## Step 3：跨模組衝突偵測（移植自 V6-financial-analyst 的「代理人交鋒」規則）

比對六份 Handoff 的結論，觸發以下任一條件即視為「衝突」：

1. **方向相反**：兩個模組對同一件事給出相反判斷（例如 S1 認為市佔穩定，但 S5 估值發現同業排名下滑）
2. **數字不一致**：不同模組引用的同一個數字有明顯落差（例如 S3 與 S4 算出的營收成長率不同）
3. **隱性推翻**：一個模組的樂觀假設，被另一個模組的數據隱含地推翻（例如 S6 論點樂觀，但 S2 護城河評分整體偏低）

觸發任一條件，產出「代理人交鋒」記錄：

```text
代理人交鋒：[衝突主題]
- [模組 A] 立場：[判斷與依據，1-2 句，附來源代號]
- [模組 B] 立場：[判斷與依據，1-2 句，附來源代號]
- 裁決：[採用哪一方、理由、若兩者都有道理如何折衷——必須明確選邊或說明加權方式，不可各打五十大板]
```

若無衝突，不需要為了「看起來有協作」虛構交鋒——這點跟 V6 的規則一致。

## Step 4：交付給 Agent 3（Freshness Auditor）

輸出：
- 合併後的 Evidence Pool（含所有 source_id、去重後的 Source Notes）
- 退回補做交叉驗證的項目清單（若有）
- 代理人交鋒記錄（若有觸發）
- 六份 Handoff 原始檔案路徑（後續 Agent 需要時可回頭查）

**注意**：此處交付對象是 Agent 3 Freshness Auditor，不是直接交給 S7。本階段做的是「來源之間是否一致」的靜態交叉驗證，不等於「這個數字是否為最新版本」——分析師目標價、共識 EPS 這類時效敏感數字，即使兩個來源彼此一致，仍可能兩者引用的都是同一個已過時版本，時效性檢查交給 reference/freshness-agent.md 的 Agent 3 專責處理，不在本階段自行判斷是否為最新。
