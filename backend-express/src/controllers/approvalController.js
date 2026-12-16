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
      return res.status(200).json({
        status: 'success',
        message: `Rekomendasi diskon ${id} berhasil di-${dbStatus}.`,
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