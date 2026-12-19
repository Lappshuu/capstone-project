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
        item_type: Joi.string().optional(),
        type: Joi.string().optional(),
        item_id: Joi.alternatives().try(Joi.number(), Joi.string()).optional(),
        product_id: Joi.alternatives().try(Joi.number(), Joi.string()).optional(),
        bundle_id: Joi.alternatives().try(Joi.number(), Joi.string()).optional(),
        id: Joi.alternatives().try(Joi.number(), Joi.string()).optional(),
        quantity: Joi.number().integer().min(1).optional(),
        qty: Joi.number().integer().min(1).optional(),
      }).unknown(true)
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
      const rawType = rawItem.item_type || rawItem.type || (rawItem.bundle_id ? 'bundle' : 'product');
      const rawId = rawItem.bundle_id ?? rawItem.item_id ?? rawItem.product_id ?? rawItem.id;
      const qty = Number(rawItem.quantity ?? rawItem.qty ?? 1);

      // Deteksi otomatis apakah ID mengarah ke bundel (misal 'BND001' atau rawType === 'bundle')
      const isBundle =
        rawType === 'bundle' ||
        (typeof rawId === 'string' && rawId.toUpperCase().startsWith('BND'));

      if (!rawId) {
        throw new Error('ID produk/bundel pada item transaksi tidak ditemukan.');
      }

      if (!isBundle) {
        const prodRes = await client.query(
          typeof rawId === 'string' && isNaN(Number(rawId))
            ? 'SELECT id, name, unit_price, current_stock FROM products WHERE sku_barcode = $1 FOR UPDATE'
            : 'SELECT id, name, unit_price, current_stock FROM products WHERE id = $1 FOR UPDATE',
          [typeof rawId === 'string' && !isNaN(Number(rawId)) ? Number(rawId) : rawId]
        );

        if (prodRes.rows.length === 0) {
          throw new Error(`Produk dengan ID ${rawId} tidak ditemukan.`);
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
      } else {
        const bundleRes = await client.query(
          typeof rawId === 'string' && isNaN(Number(rawId))
            ? 'SELECT id, bundle_name, bundle_price FROM bundles WHERE bundle_barcode = $1'
            : 'SELECT id, bundle_name, bundle_price FROM bundles WHERE id = $1',
          [typeof rawId === 'string' && !isNaN(Number(rawId)) ? Number(rawId) : rawId]
        );

        if (bundleRes.rows.length === 0) {
          throw new Error(`Paket bundel ${rawId} tidak ditemukan.`);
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

    // Gunakan total dari FE jika dikirim (misal setelah diskon bundel), jika tidak gunakan hasil hitung server
    const finalTotal = Number(req.body.total_amount ?? req.body.total ?? totalAmount);

    const invoiceNumber = `INV-${Date.now()}`;
    const trxRes = await client.query(
      'INSERT INTO transactions (invoice_number, total_amount, cashier_name) VALUES ($1, $2, $3) RETURNING *',
      [invoiceNumber, finalTotal, cashierRole]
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