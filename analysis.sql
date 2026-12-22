-- 晶圓廠製程良率異常排查
-- 執行方式：python run_sql.py analysis.sql
-- 說明：請先執行 python build_db.py 建立 fab_yield.db

-- ============================================================
-- (1) 找出完全沒有量測紀錄的閒置機台
-- 用 LEFT JOIN 保留所有機台，再以 IS NULL 篩出沒有對應 yield_logs 的設備。
-- 本次資料結果：ETCH-03、DEP-01
-- ============================================================
SELECT equipment.equipment_id,
       equipment.station,
       equipment.vendor,
       equipment.last_pm_date
FROM equipment
LEFT JOIN yield_logs
       ON equipment.equipment_id = yield_logs.equipment_id
WHERE yield_logs.log_id IS NULL
ORDER BY equipment.equipment_id;

-- ============================================================
-- (2) 各製程站點整體加權良率排序
-- 良率 = SUM(good_dies) / SUM(good_dies + bad_dies)，避免被單筆小樣本誤導。
-- 本次資料結果：Litho 96.30%、Test 96.80%、Etch 96.91%、Deposition 97.15%
-- ============================================================
SELECT equipment.station,
       ROUND(100.0 * SUM(yield_logs.good_dies) / SUM(yield_logs.good_dies + yield_logs.bad_dies), 2) AS yield_pct
FROM equipment
JOIN yield_logs
  ON equipment.equipment_id = yield_logs.equipment_id
GROUP BY equipment.station
ORDER BY yield_pct ASC;

-- ============================================================
-- (3) 依機台分組，找出整體良率低於 96% 的異常機台
-- GROUP BY 機台後，再用 HAVING 過濾彙總後的良率。
-- 本次資料結果：LITHO-03，整體良率 94.51%
-- ============================================================
SELECT equipment.station,
       equipment.vendor,
       equipment.equipment_id,
       ROUND(100.0 * SUM(yield_logs.good_dies) / SUM(yield_logs.good_dies + yield_logs.bad_dies), 2) AS yield_pct
FROM equipment
JOIN yield_logs
  ON equipment.equipment_id = yield_logs.equipment_id
GROUP BY equipment.equipment_id, equipment.station, equipment.vendor
HAVING yield_pct < 96
ORDER BY yield_pct ASC;

-- ============================================================
-- (4) 追蹤 LITHO-03 依 test_date 排序的良率與 defect_code
-- 觀察 2026-12-01 保養後，PARTICLE 是否變多、良率是否驟降至 82%–88%。
-- ============================================================
SELECT yield_logs.log_id,
       yield_logs.lot_id,
       yield_logs.equipment_id,
       yield_logs.test_date,
       yield_logs.good_dies,
       yield_logs.bad_dies,
       ROUND(100.0 * yield_logs.good_dies / (yield_logs.good_dies + yield_logs.bad_dies), 2) AS yield_pct,
       yield_logs.defect_code
FROM yield_logs
WHERE yield_logs.equipment_id = 'LITHO-03'
ORDER BY yield_logs.test_date ASC, yield_logs.log_id ASC;

-- ============================================================
-- (5) EXPLAIN QUERY PLAN：對照索引前後，SCAN 是否變成 SEARCH USING INDEX
-- 先移除既有索引，確認執行計畫為 SCAN yield_logs；
-- 再建立 idx_yield_equip，確認改為 SEARCH USING INDEX。
-- ============================================================
DROP INDEX IF EXISTS idx_yield_equipment;
DROP INDEX IF EXISTS idx_yield_equip;

EXPLAIN QUERY PLAN
SELECT *
FROM yield_logs
WHERE equipment_id = 'LITHO-03';

CREATE INDEX idx_yield_equip
ON yield_logs(equipment_id);

EXPLAIN QUERY PLAN
SELECT *
FROM yield_logs
WHERE equipment_id = 'LITHO-03';
