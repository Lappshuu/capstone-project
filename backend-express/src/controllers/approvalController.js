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

    const bundles = await db.query(
      `SELECT * FROM bundles ORDER BY id ASC`
    );

    return res.status(200).json({
      status: 'success',
      data: {
        bundles: bundles.rows,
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

  // Normalisasi status dari tombol toggle FE ke enum database
  let dbStatus = rawStatus;
  if (rawStatus === 'active') dbStatus = 'approved';
  if (rawStatus === 'inactive' || rawStatus === 'pending') dbStatus = 'rejected';

  const normalizedType = type.replace(/s$/, '');
  if (!['restock', 'bundle'].includes(normalizedType)) {
    return res.status(400).json({
      status: 'fail',
      message: "Tipe approval harus 'restock' atau 'bundle'.",
    });
  }

  try {
    const query =
      normalizedType === 'restock'
        ? 'UPDATE restock_recommendations SET approval_status = $1 WHERE id = $2 RETURNING *'
        : 'UPDATE bundles SET status = $1 WHERE id = $2 RETURNING *';

    const result = await db.query(query, [dbStatus, id]);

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