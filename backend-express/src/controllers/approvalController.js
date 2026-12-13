const Joi = require('joi');
const db = require('../config/db');

const approvalActionSchema = Joi.object({
  status: Joi.string().valid('approved', 'rejected').required().messages({
    'any.only': 'Status harus bernilai approved atau rejected',
    'any.required': 'Field status wajib diisi',
  }),
});

// GET /api/v1/approvals/pending
const getPendingApprovals = async (req, res) => {
  try {
    const restocks = await db.query(
      `SELECT r.*, p.name AS product_name, p.sku_barcode, p.current_stock
       FROM restock_recommendations r
       JOIN products p ON r.product_id = p.id
       WHERE r.approval_status = 'pending_approval'
       ORDER BY r.created_at DESC`
    );

    const bundles = await db.query(
      `SELECT * FROM bundles WHERE status = 'pending_approval' ORDER BY created_at DESC`
    );

    return res.status(200).json({
      status: 'success',
      data: {
        pending_restocks: restocks.rows,
        pending_bundles: bundles.rows,
      },
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// PATCH /api/v1/approvals/:type/:id
const processApproval = async (req, res) => {
  const { type, id } = req.params;
  const { status } = req.body;

  if (!['restock', 'bundle'].includes(type)) {
    return res.status(400).json({
      status: 'fail',
      message: "Tipe approval harus 'restock' atau 'bundle'.",
    });
  }

  try {
    const query =
      type === 'restock'
        ? 'UPDATE restock_recommendations SET approval_status = $1 WHERE id = $2 RETURNING *'
        : 'UPDATE bundles SET status = $1 WHERE id = $2 RETURNING *';

    const result = await db.query(query, [status, id]);

    if (result.rows.length === 0) {
      return res.status(404).json({
        status: 'fail',
        message: `Data ${type} dengan ID ${id} tidak ditemukan.`,
      });
    }

    return res.status(200).json({
      status: 'success',
      message: `Rekomendasi ${type} berhasil di-${status}.`,
      data: result.rows[0],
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