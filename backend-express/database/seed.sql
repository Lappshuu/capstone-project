-- 1. Seed 30 Produk Asli dari Dataset Data Science (produk.csv + stok_harian.csv terakhir)
INSERT INTO products (
    sku_barcode, name, category, unit_price, cost_price, current_stock, min_stock_threshold, status_velocity
) VALUES
('SKU001', 'Beras Premium 5kg', 'sembako', 66000, 62000, 64, 10, 'fast_moving'),
('SKU002', 'Kopi Saset', 'minuman', 1500, 1200, 26, 10, 'fast_moving'),
('SKU003', 'Cangkir Keramik', 'rumah tangga', 12000, 8000, 40, 5, 'dead_stock'),
('SKU004', 'Minyak Goreng 1L', 'sembako', 18000, 16000, 32, 10, 'fast_moving'),
('SKU005', 'Gula Pasir 1kg', 'sembako', 18000, 16000, 66, 10, 'fast_moving'),
('SKU006', 'Mi Instan Goreng', 'mi instan', 3500, 3000, 70, 10, 'fast_moving'),
('SKU007', 'Telur Ayam 1kg', 'sembako', 30000, 27000, 80, 10, 'fast_moving'),
('SKU008', 'Air Mineral 600ml', 'minuman', 3500, 2500, 38, 10, 'fast_moving'),
('SKU009', 'Susu Kental Manis Sachet', 'minuman', 2000, 1500, 37, 10, 'fast_moving'),
('SKU010', 'Tepung Terigu 1kg', 'sembako', 13000, 11000, 10, 5, 'normal'),
('SKU011', 'Teh Celup 25 pcs', 'minuman', 7500, 6000, 22, 5, 'normal'),
('SKU012', 'Sabun Mandi Batang', 'rumah tangga', 4000, 3000, 8, 5, 'normal'),
('SKU013', 'Deterjen Sachet', 'rumah tangga', 1500, 1000, 9, 5, 'normal'),
('SKU014', 'Shampo Sachet', 'rumah tangga', 1000, 500, 7, 5, 'normal'),
('SKU015', 'Kecap Manis 275ml', 'bumbu', 11000, 9000, 8, 5, 'normal'),
('SKU016', 'Biskuit Kelapa', 'camilan', 6500, 5000, 10, 5, 'normal'),
('SKU017', 'Keripik Singkong', 'camilan', 9000, 7000, 10, 5, 'normal'),
('SKU018', 'Wafer Cokelat', 'camilan', 2500, 2000, 9, 5, 'normal'),
('SKU019', 'Sabun Cuci Piring 400ml', 'rumah tangga', 11000, 9000, 7, 5, 'normal'),
('SKU020', 'Garam Dapur 500g', 'bumbu', 4000, 3000, 7, 5, 'normal'),
('SKU021', 'Kopi Bubuk 200g', 'minuman', 17000, 14000, 9, 5, 'normal'),
('SKU022', 'Gelas Kaca Isi 6', 'rumah tangga', 25000, 18000, 40, 5, 'dead_stock'),
('SKU023', 'Piring Plastik', 'rumah tangga', 8000, 5000, 38, 5, 'dead_stock'),
('SKU024', 'Lilin', 'rumah tangga', 6000, 4000, 38, 5, 'dead_stock'),
('SKU025', 'Biskuit Kaleng', 'camilan', 33000, 25000, 40, 5, 'dead_stock'),
('SKU026', 'Mi Instan Kuah', 'mi instan', 3300, 2800, 47, 10, 'fast_moving'),
('SKU027', 'Minyak Goreng 2L', 'sembako', 34000, 31000, 49, 10, 'fast_moving'),
('SKU028', 'Keripik Balado', 'camilan', 11000, 8000, 39, 5, 'dead_stock'),
('SKU029', 'Mangkuk Keramik', 'rumah tangga', 14000, 9000, 40, 5, 'dead_stock'),
('SKU030', 'Termos Kecil', 'rumah tangga', 42000, 30000, 39, 5, 'dead_stock')
ON CONFLICT (sku_barcode) DO NOTHING;

-- 2. Seed Contoh Paket Bundel (1 Sudah Approved untuk Tes Scan Kasir, 1 Pending untuk Tes Approval Owner)
INSERT INTO bundles (bundle_barcode, bundle_name, bundle_price, total_margin, status)
VALUES
('BND001', 'Paket Ngopi Santai (Kopi Bubuk + Cangkir Keramik)', 25000, 3000, 'approved'),
('BND002', 'Paket Sarapan Hemat (Beras 5kg + Piring Plastik)', 71000, 4000, 'pending_approval')
ON CONFLICT (bundle_barcode) DO NOTHING;

-- 3. Seed Detail Item dalam Bundel
INSERT INTO bundle_items (bundle_id, product_id, quantity)
SELECT b.id, p.id, 1
FROM bundles b, products p
WHERE (b.bundle_barcode = 'BND001' AND p.sku_barcode IN ('SKU021', 'SKU003'))
   OR (b.bundle_barcode = 'BND002' AND p.sku_barcode IN ('SKU001', 'SKU023'));

-- 4. Seed Contoh Rekomendasi Restock AI (Untuk Tes Endpoint GET /approvals/pending)
INSERT INTO restock_recommendations (product_id, predicted_stockout_date, recommended_qty, approval_status)
SELECT id, CURRENT_DATE + INTERVAL '2 days', 25, 'pending_approval'
FROM products
WHERE sku_barcode IN ('SKU014', 'SKU019');
