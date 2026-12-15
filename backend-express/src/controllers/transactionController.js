const Joi = require('joi');
const db = require('../config/db');

const createTransactionSchema = Joi.object({
  payment_method: Joi.string().default('cash'),
  total_amount: Joi.number().optional(),
  total: Joi.number().optional(),
  cashier_name: Joi.string().optional(),
  items: Joi.array()
    .items(
      Joi.object({
        item_type: Joi.string().valid('product', 'bundle').default('product'),
        item_id: Joi.number().integer().positive().optional(),
        product_id: Joi.number().integer().positive().optional(),
        id: Joi.number().integer().positive().optional(),
        quantity: Joi.number().integer().min(1).optional(),
        qty: Joi.number().integer().min(1).optional(),
        unit_price: Joi.number().optional(),
        price: Joi.number().optional(),
        name: Joi.string().optional(),
      })
    )
    .min(1)
    .required()
    .messages({
      'array.min': 'Keranjang belanja tidak boleh kosong',
    }),
}).unknown(true);

// GET /api/v1/transactions
const getAllTransactions = async (req, res) => {
  try {
    const trxResult = await db.query(
      'SELECT * FROM transactions ORDER BY created_at DESC'
    );

    const itemsResult = await db.query(
      `SELECT ti.*, p.name AS product_name, b.bundle_name
       FROM transaction_items ti
       LEFT JOIN products p ON ti.product_id = p.id
       LEFT JOIN bundles b ON ti.bundle_id = b.id`
    );

    const itemsByTrx = {};
    for (const row of itemsResult.rows) {
      if (!itemsByTrx[row.transaction_id]) {
        itemsByTrx[row.transaction_id] = [];
      }
      itemsByTrx[row.transaction_id].push({
        ...row,
        name: row.product_name || row.bundle_name || 'Item',
        qty: row.quantity,
      });
    }

    const transactions = trxResult.rows.map((trx) => ({
      ...trx,
      items: itemsByTrx[trx.id] || [],
    }));

    return res.status(200).json({
      status: 'success',
      data: transactions,
    });
  } catch (err) {
    return res.status(500).json({ status: 'fail', message: err.message });
  }
};

// POST /api/v1/transactions
const createTransaction = async (req, res) => {
  const { payment_method = 'cash', items } = req.body;
  const cashierRole = req.body.cashier_name || req.user?.role || 'cashier';
  const client = await db.getClient();

  try {
    await client.query('BEGIN');

    let totalAmount = 0;
    const processedItems = [];

    for (const rawItem of items) {
      const itemType = rawItem.item_type || 'product';
      const targetId = rawItem.item_id ?? rawItem.product_id ?? rawItem.id;
      const qty = Number(rawItem.quantity ?? rawItem.qty ?? 1);

      if (!targetId) {
        throw new Error('ID produk/bundel pada item transaksi tidak ditemukan.');
      }

      if (itemType === 'product') {
        const prodRes = await client.query(
          'SELECT id, name, unit_price, current_stock FROM products WHERE id = $1 FOR UPDATE',
          [targetId]
        );

        if (prodRes.rows.length === 0) {
          throw new Error(`Produk dengan ID ${targetId} tidak ditemukan.`);
        }

        const product = prodRes.rows[0];
        if (product.current_stock < qty) {
          throw new Error(
            `Stok '${product.name}' tidak mencukupi (tersisa ${product.current_stock}, diminta ${qty}).`
          );
        }

        await client.query(
          'UPDATE products SET current_stock = current_stock - $1, updated_at = NOW() WHERE id = $2',
          [qty, product.id]
        );

        const subtotal = Number(product.unit_price) * qty;
        totalAmount += subtotal;
        processedItems.push({
          product_id: product.id,
          bundle_id: null,
          name: product.name,
          quantity: qty,
          qty,
          unit_price: product.unit_price,
          subtotal,
        });
      } else if (itemType === 'bundle') {
        const bundleRes = await client.query(
          "SELECT id, bundle_name, bundle_price FROM bundles WHERE id = $1 AND status = 'approved'",
          [targetId]
        );

        if (bundleRes.rows.length === 0) {
          throw new Error(`Paket bundel ID ${targetId} tidak ditemukan atau belum disetujui.`);
        }

        const bundle = bundleRes.rows[0];
        const bundleItemsRes = await client.query(
          'SELECT product_id, quantity FROM bundle_items WHERE bundle_id = $1',
          [bundle.id]
        );

        for (const comp of bundleItemsRes.rows) {
          const totalNeeded = comp.quantity * qty;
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

          await client.query(
            'UPDATE products SET current_stock = current_stock - $1, updated_at = NOW() WHERE id = $2',
            [totalNeeded, compProd.id]
          );
        }

        const subtotal = Number(bundle.bundle_price) * qty;
        totalAmount += subtotal;
        processedItems.push({
          product_id: null,
          bundle_id: bundle.id,
          name: bundle.bundle_name,
          quantity: qty,
          qty,
          unit_price: bundle.bundle_price,
          subtotal,
        });
      }
    }

    const invoiceNumber = `INV-${Date.now()}`;
    const trxRes = await client.query(
      'INSERT INTO transactions (invoice_number, total_amount, cashier_name) VALUES ($1, $2, $3) RETURNING *',
      [invoiceNumber, totalAmount, cashierRole]
    );
    const newTrx = trxRes.rows[0];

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
        ...newTrx,
        payment_method,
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

module.exports = { getAllTransactions, createTransaction, createTransactionSchema };