const Joi = require('joi');
const db = require('../config/db');

const updateStockSchema = Joi.object({
  stock_qty: Joi.number().integer().min(0).required().messages({
    'number.base': 'Stok harus berupa angka',
    'number.min': 'Stok tidak boleh kurang dari 0',
    'any.required': 'Field stock_qty wajib diisi',
  }),
});

// GET /api/v1/products
const getAllProducts = async (req, res) => {
  try {
    const result = await db.query(
      'SELECT * FROM products ORDER BY name ASC'
    );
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
    // 1. Cek di tabel products (item satuan)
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

    // 2. Cek di tabel bundles (paket bundel 1-harga yang statusnya approved)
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

// PATCH /api/v1/products/:id/stock
const updateProductStock = async (req, res) => {
  const { id } = req.params;
  const { stock_qty } = req.body;

  try {
    const result = await db.query(
      'UPDATE products SET current_stock = $1, updated_at = NOW() WHERE id = $2 RETURNING *',
      [stock_qty, id]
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
  updateProductStock,
  updateStockSchema,
};