# 晶圓廠製程良率異常排查

本作品用 SQLite 模擬一座晶圓廠的設備、批號與量測紀錄，並以 SQL 逐步排查良率異常。資料由 `build_db.py` 隨機產生，查詢由 `run_sql.py` 執行。

## 背景

產線涵蓋 Litho、Etch、Deposition、Test 四個站點。正常機台良率約在 95%–99%。排查目標是找出：

- 完全沒有量測紀錄的閒置機台
- 各站點整體良率差異
- 整體良率偏低的異常機台
- 異常是否與保養後的缺陷碼變化有關
- 依機台查詢時，索引能否把全表掃描改成索引搜尋

本次整理所依據的排查結果如下。因為 `build_db.py` 每次都會重新隨機配置閒置機台與異常機台，重建資料庫後請依同樣 5 步重新查詢。

## 資料表結構

資料庫檔名為 `fab_yield.db`，包含三張表。

### equipment

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| equipment_id | TEXT PRIMARY KEY | 機台編號 |
| station | TEXT | 製程站點：Litho、Etch、Deposition、Test |
| vendor | TEXT | 設備供應商 |
| last_pm_date | TEXT | 最近一次保養日期 |

本次資料共 10 台機台，`last_pm_date` 皆為 `2026-12-01`。

### lots

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| lot_id | TEXT PRIMARY KEY | 批號 |
| product | TEXT | 產品：SSD-Ctrl-A、SSD-Ctrl-B |
| wafer_count | INTEGER | 晶圓片數 |
| start_date | TEXT | 開工日期，落在 2026-10-01 至 2026-12-20 |

本次資料共 120 個批號。

### yield_logs

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| log_id | INTEGER PRIMARY KEY AUTOINCREMENT | 量測流水號 |
| lot_id | TEXT | 對應批號 |
| equipment_id | TEXT | 對應機台 |
| test_date | TEXT | 量測日期 |
| good_dies | INTEGER | 良品 die 數 |
| bad_dies | INTEGER | 不良 die 數 |
| defect_code | TEXT | 缺陷碼，少數紀錄為 NULL |

本次資料共 400 筆量測。單筆良率計算方式為：

```text
yield_pct = good_dies / (good_dies + bad_dies) * 100
```

站點或機台的整體良率則使用加權計算：

```text
yield_pct = SUM(good_dies) / SUM(good_dies + bad_dies) * 100
```

## 五步排查結果

完整 SQL 見 `analysis.sql`。

### 1. 找出閒置機台

使用 `LEFT JOIN` 與 `IS NULL`，找出沒有任何 `yield_logs` 的機台。

結果：`ETCH-03`（Etch / Lam）、`DEP-01`（Deposition / AMAT）。

處置建議：先確認這兩台是計畫停機、待料，還是量測資料漏傳。若現場其實有跑貨，應補齊量測紀錄；若確定閒置，可安排產能調度或保養，避免把「沒資料」誤判成「良率正常」。

### 2. 比較各站點整體加權良率

依 `station` 分組，由低到高排序。

| station | yield_pct |
| --- | ---: |
| Litho | 96.30 |
| Test | 96.80 |
| Etch | 96.91 |
| Deposition | 97.15 |

Litho 站整體良率最低，後續應優先往光刻機台追查。

### 3. 找出整體良率低於 96% 的機台

依機台分組後，用 `HAVING yield_pct < 96` 過濾。

結果：`LITHO-03`（Litho / Nikon），整體良率 **94.51%**。其餘有跑貨機台皆高於 96%。

處置建議：先將 `LITHO-03` 列為觀察或暫停放量對象，並核對該機台近期量測明細，避免異常批號繼續往下游流動。

### 4. 追蹤 LITHO-03 的良率與缺陷碼

將 `LITHO-03` 的量測依 `test_date` 排序後可見：

- `2026-12-01` 當天及之前共 36 筆，整體良率 97.09%，表現正常
- `2026-12-01` 之後共 10 筆，整體良率降至 85.45%
- 保養後單筆良率落在 82%–88%，且 `defect_code` 多數為 `PARTICLE`

處置建議：

1. 立即對 `LITHO-03` 執行 hold，暫停新批號上機。
2. 針對 2026-12-01 保養後的 PARTICLE 異常做清機：檢查腔體、光罩與晶圓傳送路徑的微粒污染。
3. 清機後重新做粒子監控與試產，確認良率回到 95% 以上再解除 hold。
4. 回溯 2026-12-07 之後由 `LITHO-03` 處理的批號，必要時加測或隔離。

### 5. 對照索引前後的查詢計畫

建立索引前：

```text
SCAN yield_logs
```

建立 `idx_yield_equip` 之後：

```text
SEARCH yield_logs USING INDEX idx_yield_equip (equipment_id=?)
```

代表依 `equipment_id` 查詢時，SQLite 會改走索引搜尋，不必每次掃描整張 `yield_logs`。

## 本地重現方式

環境需求：Python 3，只需內建模組 `sqlite3`、`random`、`datetime`。

1. 建立或重建資料庫：

```bash
python build_db.py
```

成功時會印出三張表的筆數，例如：

```text
equipment: 10
lots: 120
yield_logs: 400
```

2. 執行完整排查 SQL：

```bash
python run_sql.py analysis.sql
```

3. 若要自行改查詢，可編輯 `query.sql` 後執行：

```bash
python run_sql.py query.sql
```

`fab_yield.db` 不會納入版本庫，請在本地用 `build_db.py` 重建。
