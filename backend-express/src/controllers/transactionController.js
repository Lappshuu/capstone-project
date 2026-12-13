const Joi = require('joi');
const db = require('../config/db');

const createTransactionSchema = Joi.object({
  payment_method: Joi.string().valid('cash', 'qris', 'transfer').default('cash'),
  items: Joi.array()
    .items(
      Joi.object({
        item_type: Joi.string().valid('product', 'bundle').required(),
        item_id: Joi.number().integer().positive().required(),
        quantity: Joi.number().integer().min(1).required(),
      })
    )
    .min(1)
    .required()
    .messages({
      'array.min': 'Keranjang belanja tidak boleh kosong',
    }),
});

// POST /api/v1/transactions
const createTransaction = async (req, res) => {
  const { payment_method, items } = req.body;
  const cashierRole = req.user?.role || 'kasir';
  const client = await db.getClient();

  try {
    await client.query('BEGIN');

    let totalAmount = 0;
    const processedItems = [];

    for (const item of items) {
      if (item.item_type === 'product') {
        const prodRes = await client.query(
          'SELECT id, name, unit_price, current_stock FROM products WHERE id = $1 FOR UPDATE',
          [item.item_id]
        );

        if (prodRes.rows.length === 0) {
          throw new Error(`Produk dengan ID ${item.item_id} tidak ditemukan.`);
        }

        const product = prodRes.rows[0];
        if (product.current_stock < item.quantity) {
          throw new Error(
            `Stok '${product.name}' tidak mencukupi (tersisa ${product.current_stock}, diminta ${item.quantity}).`
          );
        }

        // Potong stok satuan
        await client.query(
          'UPDATE products SET current_stock = current_stock - $1, updated_at = NOW() WHERE id = $2',
          [item.quantity, product.id]
        );

        const subtotal = Number(product.unit_price) * item.quantity;
        totalAmount += subtotal;
        processedItems.push({
          product_id: product.id,
          bundle_id: null,
          quantity: item.quantity,
          unit_price: product.unit_price,
          subtotal,
        });
      } else if (item.item_type === 'bundle') {
        const bundleRes = await client.query(
          "SELECT id, bundle_name, bundle_price FROM bundles WHERE id = $1 AND status = 'approved'",
          [item.item_id]
        );

        if (bundleRes.rows.length === 0) {
          throw new Error(`Paket bundel ID ${item.item_id} tidak ditemukan atau belum disetujui.`);
        }

        const bundle = bundleRes.rows[0];

        // Ambil seluruh isi produk komponen di dalam bundel
        const bundleItemsRes = await client.query(
          'SELECT product_id, quantity FROM bundle_items WHERE bundle_id = $1',
          [bundle.id]
        );

        for (const comp of bundleItemsRes.rows) {
          const totalNeeded = comp.quantity * item.quantity;
          const compProdRes = await client.query(
            'SELECT id, name, current_stock FROM products WHERE id = $1 FOR UPDATE',
            [comp.product_id]
          );

          const compProd = compProdRes.rows[0];
          if (!compProd || compProd.current_stock < totalNeeded) {
            throw new Error(
              `Stok komponen '${compProd?.name || comp.product_id}' untuk bundel '${bundle.bundle_name}' tidak mencukupi.`
            );
          }

          // Potong stok masing-masing komponen bundel
          await client.query(
            'UPDATE products SET current_stock = current_stock - $1, updated_at = NOW() WHERE id = $2',
            [totalNeeded, compProd.id]
          );
        }

        const subtotal = Number(bundle.bundle_price) * item.quantity;
        totalAmount += subtotal;
        processedItems.push({
          product_id: null,
          bundle_id: bundle.id,
          quantity: item.quantity,
          unit_price: bundle.bundle_price,
          subtotal,
        });
      }
    }

    // Simpan header transaksi sesuai kolom schema.sql (invoice_number, total_amount, cashier_name)
    const invoiceNumber = `INV-${Date.now()}`;
    const trxRes = await client.query(
      'INSERT INTO transactions (invoice_number, total_amount, cashier_name) VALUES ($1, $2, $3) RETURNING *',
      [invoiceNumber, totalAmount, cashierRole]
    );
    const newTrx = trxRes.rows[0];

    // Simpan rincian item transaksi sesuai kolom schema.sql
    for (const pItem of processedItems) {
      await client.query(
        'INSERT INTO transaction_items (transaction_id, product_id, bundle_id, quantity, subtotal) VALUES ($1, $2, $3, $4, $5)',
        [
          newTrx.id,
          pItem.product_id,
          pItem.bundle_id,
          pItem.quantity,
          pItem.subtotal,
        ]
      );
    }

    await client.query('COMMIT');

    return res.status(201).json({
      status: 'success',
      message: 'Transaksi berhasil & stok otomatis diperbarui.',
      data: {
        transaction: {
          ...newTrx,
          payment_method,
        },
        items: processedItems,
      },
    });
  } catch (err) {
    await client.query('ROLLBACK');
    return res.status(400).json({
      status: 'fail',
      message: err.message,
    });
  } finally {
    client.release();
  }
};

module.exports = { createTransaction, createTransactionSchema };