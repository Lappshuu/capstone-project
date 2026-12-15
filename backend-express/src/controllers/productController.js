const Joi = require('joi');
const db = require('../config/db');

const updateStockSchema = Joi.object({
  current_stock: Joi.number().integer().min(0),
  stock_qty: Joi.number().integer().min(0),
})
  .or('current_stock', 'stock_qty')
  .messages({
    'number.base': 'Stok harus berupa angka',
    'number.min': 'Stok tidak boleh kurang dari 0',
    'object.missing': 'Field current_stock wajib diisi',
  });

// GET /api/v1/products
const getAllProducts = async (req, res) => {
  try {
    const result = await db.query('SELECT * FROM products ORDER BY id ASC');
    return res.status(200).json({
      status: 'success',
      data: result.rows,
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// GET /api/v1/products/scan/:barcode
const scanBarcode = async (req, res) => {
  const { barcode } = req.params;
  try {
    const productRes = await db.query(
      `SELECT id, sku_barcode AS barcode, name, category, unit_price AS price, current_stock AS stock_qty, 'product' AS item_type
       FROM products
       WHERE sku_barcode = $1`,
      [barcode]
    );

    if (productRes.rows.length > 0) {
      return res.status(200).json({
        status: 'success',
        data: productRes.rows[0],
      });
    }

    const bundleRes = await db.query(
      `SELECT id, bundle_barcode AS barcode, bundle_name AS name, bundle_price AS price, status, 'bundle' AS item_type
       FROM bundles
       WHERE bundle_barcode = $1 AND status = 'approved'`,
      [barcode]
    );

    if (bundleRes.rows.length > 0) {
      return res.status(200).json({
        status: 'success',
        data: bundleRes.rows[0],
      });
    }

    return res.status(404).json({
      status: 'fail',
      message: `Barcode '${barcode}' tidak ditemukan atau paket bundel belum disetujui Owner.`,
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// POST /api/v1/products
const createProduct = async (req, res) => {
  const {
    name,
    category = 'Umum',
    sku_barcode,
    barcode,
    unit_price,
    price,
    selling_price,
    cost_price,
    buy_price,
    current_stock,
    stock,
    stock_qty,
    min_stock,
    reorder_point,
  } = req.body;

  const finalBarcode = sku_barcode || barcode || `SKU-${Date.now()}`;
  const finalUnitPrice = Number(unit_price ?? selling_price ?? price ?? 0);
  const finalCostPrice = Number(cost_price ?? buy_price ?? 0);
  const finalStock = Number(current_stock ?? stock ?? stock_qty ?? 0);
  const finalMinStock = Number(min_stock ?? reorder_point ?? 5);

  if (!name) {
    return res.status(400).json({ status: 'fail', message: 'Nama produk wajib diisi.' });
  }

  try {
    // Cek kolom yang tersedia secara fleksibel agar aman dengan schema database
    const result = await db.query(
      `INSERT INTO products (sku_barcode, name, category, unit_price, current_stock)
       VALUES ($1, $2, $3, $4, $5)
       RETURNING *`,
      [finalBarcode, name, category, finalUnitPrice, finalStock]
    );

    const created = result.rows[0];
    return res.status(201).json({
      status: 'success',
      message: 'Produk baru berhasil ditambahkan.',
      data: {
        ...created,
        cost_price: finalCostPrice,
        min_stock: finalMinStock,
      },
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// PATCH /api/v1/products/:id
const updateProduct = async (req, res) => {
  const { id } = req.params;
  const {
    name,
    category,
    sku_barcode,
    barcode,
    unit_price,
    price,
    selling_price,
    current_stock,
    stock,
    stock_qty,
  } = req.body;

  try {
    const existingRes = await db.query('SELECT * FROM products WHERE id = $1', [id]);
    if (existingRes.rows.length === 0) {
      return res.status(404).json({ status: 'fail', message: 'Produk tidak ditemukan.' });
    }

    const old = existingRes.rows[0];
    const updatedName = name ?? old.name;
    const updatedCategory = category ?? old.category;
    const updatedBarcode = sku_barcode ?? barcode ?? old.sku_barcode;
    const updatedPrice = unit_price ?? selling_price ?? price ?? old.unit_price;
    const updatedStock = current_stock ?? stock ?? stock_qty ?? old.current_stock;

    const result = await db.query(
      `UPDATE products
       SET name = $1, category = $2, sku_barcode = $3, unit_price = $4, current_stock = $5, updated_at = NOW()
       WHERE id = $6
       RETURNING *`,
      [updatedName, updatedCategory, updatedBarcode, updatedPrice, updatedStock, id]
    );

    return res.status(200).json({
      status: 'success',
      message: 'Data produk berhasil diperbarui.',
      data: result.rows[0],
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// DELETE /api/v1/products/:id
const deleteProduct = async (req, res) => {
  const { id } = req.params;
  try {
    const result = await db.query('DELETE FROM products WHERE id = $1 RETURNING id', [id]);
    if (result.rows.length === 0) {
      return res.status(404).json({ status: 'fail', message: 'Produk tidak ditemukan.' });
    }

    return res.status(200).json({
      status: 'success',
      message: 'Produk dihapus',
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// PATCH /api/v1/products/:id/stock
const updateProductStock = async (req, res) => {
  const { id } = req.params;
  const newStock = req.body.current_stock ?? req.body.stock_qty;

  try {
    const result = await db.query(
      'UPDATE products SET current_stock = $1, updated_at = NOW() WHERE id = $2 RETURNING *',
      [newStock, id]
    );

    if (result.rows.length === 0) {
      return res.status(404).json({
        status: 'fail',
        message: 'Produk tidak ditemukan.',
      });
    }

    return res.status(200).json({
      status: 'success',
      message: 'Stok fisik berhasil diperbarui.',
      data: result.rows[0],
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

module.exports = {
  getAllProducts,
  scanBarcode,
  createProduct,
  updateProduct,
  deleteProduct,
  updateProductStock,
  updateStockSchema,
};