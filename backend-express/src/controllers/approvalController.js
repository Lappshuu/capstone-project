const Joi = require('joi');
const db = require('../config/db');

const approvalActionSchema = Joi.object({
  status: Joi.string()
    .valid('approved', 'rejected', 'active', 'inactive', 'pending', 'pending_approval')
    .required()
    .messages({
      'any.only': 'Status tidak valid',
      'any.required': 'Field status wajib diisi',
    }),
}).unknown(true);

// GET /api/v1/approvals/pending
const getPendingApprovals = async (req, res) => {
  try {
    const restocks = await db.query(
      `SELECT r.*, p.name AS product_name, p.sku_barcode, p.current_stock
       FROM restock_recommendations r
       JOIN products p ON r.product_id = p.id
       ORDER BY r.created_at DESC`
    );

    const bundlesRes = await db.query(`SELECT * FROM bundles ORDER BY id ASC`);
    const bundleItemsRes = await db.query(
      `SELECT bi.*, p.name AS product_name, p.sku_barcode, p.unit_price
       FROM bundle_items bi
       LEFT JOIN products p ON bi.product_id = p.id`
    );

    const itemsByBundle = {};
    for (const row of bundleItemsRes.rows) {
      if (!itemsByBundle[row.bundle_id]) {
        itemsByBundle[row.bundle_id] = [];
      }
      itemsByBundle[row.bundle_id].push({
        product_id: row.product_id,
        sku: row.sku_barcode,
        name: row.product_name || 'Produk',
        qty: row.quantity,
        quantity: row.quantity,
        unit_price: Number(row.unit_price || 0),
      });
    }

    const formattedBundles = bundlesRes.rows.map((b) => {
      const comps = itemsByBundle[b.id] || [];
      const normalPrice = comps.reduce(
        (sum, item) => sum + item.unit_price * item.qty,
        0
      );
      const bundlePrice = Number(b.bundle_price || 0);
      const margin = Number(
        b.total_margin ?? b.estimated_margin ?? Math.max(0, bundlePrice - normalPrice * 0.8)
      );

      return {
        ...b,
        bundle_name: b.bundle_name || b.name || 'Paket Bundel',
        items: comps,
        normal_price: Number(b.normal_price ?? normalPrice),
        bundle_price: bundlePrice,
        total_margin: margin,
        estimated_margin: margin,
        status: b.status || 'approved',
      };
    });

    return res.status(200).json({
      status: 'success',
      data: {
        bundles: formattedBundles,
        restocks: restocks.rows,
      },
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// PATCH /api/v1/approvals/:type/:id
const processApproval = async (req, res) => {
  const { type, id } = req.params;
  const rawStatus = req.body.status;

  let dbStatus = rawStatus;
  if (rawStatus === 'active') dbStatus = 'approved';
  if (rawStatus === 'inactive' || rawStatus === 'pending') dbStatus = 'rejected';

  const normalizedType = type.replace(/s$/, '');
  if (!['restock', 'bundle', 'discount'].includes(normalizedType)) {
    return res.status(400).json({
      status: 'fail',
      message: "Tipe approval harus 'restock', 'bundle', atau 'discount'.",
    });
  }

  try {
    // Jika tipe 'discount' belum memiliki tabel database khusus, langsung kembalikan sukses agar FE tidak 400
const Joi = require('joi');
const db = require('../config/db');

const approvalActionSchema = Joi.object({
  status: Joi.string()
    .valid('approved', 'rejected', 'active', 'inactive', 'pending', 'pending_approval')
    .required()
    .messages({
      'any.only': 'Status tidak valid',
      'any.required': 'Field status wajib diisi',
    }),
}).unknown(true);

// GET /api/v1/approvals/pending
const getPendingApprovals = async (req, res) => {
  try {
    const restocks = await db.query(
      `SELECT r.*, p.name AS product_name, p.sku_barcode, p.current_stock
       FROM restock_recommendations r
       JOIN products p ON r.product_id = p.id
       ORDER BY r.created_at DESC`
    );

    const bundlesRes = await db.query(`SELECT * FROM bundles ORDER BY id ASC`);
    const bundleItemsRes = await db.query(
      `SELECT bi.*, p.name AS product_name, p.sku_barcode, p.unit_price
       FROM bundle_items bi
       LEFT JOIN products p ON bi.product_id = p.id`
    );

    const itemsByBundle = {};
    for (const row of bundleItemsRes.rows) {
      if (!itemsByBundle[row.bundle_id]) {
        itemsByBundle[row.bundle_id] = [];
      }
      itemsByBundle[row.bundle_id].push({
        product_id: row.product_id,
        sku: row.sku_barcode,
        name: row.product_name || 'Produk',
        qty: row.quantity,
        quantity: row.quantity,
        unit_price: Number(row.unit_price || 0),
      });
    }

    const formattedBundles = bundlesRes.rows.map((b) => {
      const comps = itemsByBundle[b.id] || [];
      const normalPrice = comps.reduce(
        (sum, item) => sum + item.unit_price * item.qty,
        0
      );
      const bundlePrice = Number(b.bundle_price || 0);
      const margin = Number(
        b.total_margin ?? b.estimated_margin ?? Math.max(0, bundlePrice - normalPrice * 0.8)
      );

      return {
        ...b,
        bundle_name: b.bundle_name || b.name || 'Paket Bundel',
        items: comps,
        normal_price: Number(b.normal_price ?? normalPrice),
        bundle_price: bundlePrice,
        total_margin: margin,
        estimated_margin: margin,
        status: b.status || 'approved',
      };
    });

    return res.status(200).json({
      status: 'success',
      data: {
        bundles: formattedBundles,
        restocks: restocks.rows,
      },
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// PATCH /api/v1/approvals/:type/:id
const processApproval = async (req, res) => {
  const { type, id } = req.params;
  const rawStatus = req.body.status;

  let dbStatus = rawStatus;
  if (rawStatus === 'active') dbStatus = 'approved';
  if (rawStatus === 'inactive' || rawStatus === 'pending') dbStatus = 'rejected';

  const normalizedType = type.replace(/s$/, '');
  if (!['restock', 'bundle', 'discount'].includes(normalizedType)) {
    return res.status(400).json({
      status: 'fail',
      message: "Tipe approval harus 'restock', 'bundle', atau 'discount'.",
    });
  }

  try {
    // Jika tipe 'discount' belum memiliki tabel database khusus, langsung kembalikan sukses agar FE tidak 400
if (normalizedType === 'discount') {
      await db.query(`
        CREATE TABLE IF NOT EXISTS active_discounts (
          discount_id VARCHAR(100) PRIMARY KEY,
          status VARCHAR(30) NOT NULL DEFAULT 'approved',
          updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
      `);

      await db.query(
        `INSERT INTO active_discounts (discount_id, status, updated_at)
         VALUES ($1, $2, CURRENT_TIMESTAMP)
         ON CONFLICT (discount_id)
         DO UPDATE SET status = EXCLUDED.status, updated_at = CURRENT_TIMESTAMP`,
        [id, dbStatus]
      );

      return res.status(200).json({
        status: 'success',
        message: `Rekomendasi diskon ${id} berhasil di-${dbStatus}.`,
        data: { id, status: dbStatus },
      });
    }

    // Simpan perubahan status untuk bundel hasil generate AI di tabel bundle_suggestions
    if (normalizedType === 'bundle' && String(id).startsWith('BND-AI-')) {
      const latestRes = await db.query(
        'SELECT id, bundle_data FROM bundle_suggestions ORDER BY created_at DESC LIMIT 1'
      );

      if (latestRes.rows.length === 0) {
        return res.status(404).json({
          status: 'fail',
          message: `Data bundle_suggestions tidak ditemukan.`,
        });
      }

      const row = latestRes.rows[0];
      const currentData = row.bundle_data || {};
      const bundles = Array.isArray(currentData.bundles) ? currentData.bundles : [];
      const found = bundles.some((b) => b.id === id);

      if (!found) {
        return res.status(404).json({
          status: 'fail',
          message: `Data bundle dengan ID ${id} tidak ditemukan.`,
        });
      }

      const updatedBundles = bundles.map((b) =>
        b.id === id ? { ...b, status: dbStatus } : b
      );

      await db.query(
        'UPDATE bundle_suggestions SET bundle_data = $1 WHERE id = $2',
        [JSON.stringify({ ...currentData, bundles: updatedBundles }), row.id]
      );

      return res.status(200).json({
        status: 'success',
        message: `Rekomendasi bundle ${id} berhasil di-${dbStatus}.`,
        data: {
          id,
          status: dbStatus,
        },
      });
    }

    const isNumericId = !isNaN(Number(id));
    const query =
      normalizedType === 'restock'
        ? 'UPDATE restock_recommendations SET approval_status = $1 WHERE id = $2 RETURNING *'
        : isNumericId
          ? 'UPDATE bundles SET status = $1 WHERE id = $2 RETURNING *'
          : 'UPDATE bundles SET status = $1 WHERE bundle_barcode = $2 RETURNING *';

    const result = await db.query(query, [dbStatus, isNumericId ? Number(id) : id]);

    if (result.rows.length === 0) {
      return res.status(404).json({
        status: 'fail',
        message: `Data ${normalizedType} dengan ID ${id} tidak ditemukan.`,
      });
    }

    return res.status(200).json({
      status: 'success',
      message: `Rekomendasi ${normalizedType} berhasil di-${dbStatus}.`,
      data: {
        ...result.rows[0],
        status: dbStatus,
      },
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

module.exports = {
  getPendingApprovals,
  processApproval,
  approvalActionSchema,
};

    // Simpan perubahan status untuk bundel hasil generate AI di tabel bundle_suggestions
    if (normalizedType === 'bundle' && String(id).startsWith('BND-AI-')) {
      const latestRes = await db.query(
        'SELECT id, bundle_data FROM bundle_suggestions ORDER BY created_at DESC LIMIT 1'
      );

      if (latestRes.rows.length === 0) {
        return res.status(404).json({
          status: 'fail',
          message: `Data bundle_suggestions tidak ditemukan.`,
        });
      }

      const row = latestRes.rows[0];
      const currentData = row.bundle_data || {};
      const bundles = Array.isArray(currentData.bundles) ? currentData.bundles : [];
      const found = bundles.some((b) => b.id === id);

      if (!found) {
        return res.status(404).json({
          status: 'fail',
          message: `Data bundle dengan ID ${id} tidak ditemukan.`,
        });
      }

      const updatedBundles = bundles.map((b) =>
        b.id === id ? { ...b, status: dbStatus } : b
      );

      await db.query(
        'UPDATE bundle_suggestions SET bundle_data = $1 WHERE id = $2',
        [JSON.stringify({ ...currentData, bundles: updatedBundles }), row.id]
      );

      return res.status(200).json({
        status: 'success',
        message: `Rekomendasi bundle ${id} berhasil di-${dbStatus}.`,
        data: {
          id,
          status: dbStatus,
        },
      });
    }

    const isNumericId = !isNaN(Number(id));
    const query =
      normalizedType === 'restock'
        ? 'UPDATE restock_recommendations SET approval_status = $1 WHERE id = $2 RETURNING *'
        : isNumericId
          ? 'UPDATE bundles SET status = $1 WHERE id = $2 RETURNING *'
          : 'UPDATE bundles SET status = $1 WHERE bundle_barcode = $2 RETURNING *';

    const result = await db.query(query, [dbStatus, isNumericId ? Number(id) : id]);

    if (result.rows.length === 0) {
      return res.status(404).json({
        status: 'fail',
        message: `Data ${normalizedType} dengan ID ${id} tidak ditemukan.`,
      });
    }

    return res.status(200).json({
      status: 'success',
      message: `Rekomendasi ${normalizedType} berhasil di-${dbStatus}.`,
      data: {
        ...result.rows[0],
        status: dbStatus,
      },
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

module.exports = {
  getPendingApprovals,
  processApproval,
  approvalActionSchema,
};
