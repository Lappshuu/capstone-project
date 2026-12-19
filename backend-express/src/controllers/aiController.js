const axios = require('axios');
const Joi = require('joi');
const db = require('../config/db');

const AI_BUNDLE_URL = (process.env.AI_BUNDLE_URL || process.env.AI_SERVICE_URL || 'http://localhost:8000').replace(/\/$/, '');
const AI_FORECAST_URL = (process.env.AI_FORECAST_URL || process.env.AI_SERVICE_URL || 'http://localhost:8000').replace(/\/$/, '');
const AI_COPILOT_URL = (process.env.AI_COPILOT_URL || process.env.AI_FORECAST_URL || process.env.AI_SERVICE_URL || 'http://localhost:8000').replace(/\/$/, '');
const AI_API_KEY = (process.env.AI_API_KEY || '').trim();

const copilotSchema = Joi.object({
  user_role: Joi.string().optional(),
  prompt: Joi.string().min(2).max(1000).required().messages({
    'string.empty': 'Pertanyaan tidak boleh kosong',
    'any.required': 'Field prompt wajib diisi',
  }),
}).unknown(true);

// POST /api/v1/ai/stock-forecast
const getStockForecast = async (req, res) => {
  try {
    const response = await axios.post(`${AI_FORECAST_URL}/ml/predict-restock`, req.body, {
      timeout: 30000,
    });
    return res.status(200).json({
      status: 'success',
      data: response.data,
    });
  } catch (err) {
    return res.status(err.response?.status || 503).json({
      status: 'fail',
      message: 'Layanan AI Smart Stock-Up gagal memproses permintaan.',
      railway_error: err.response?.data || err.message,
    });
  }
};

// POST /api/v1/ai/bundle-suggest
const getBundleSuggestion = async (req, res) => {
  try {
    const response = await axios.post(`${AI_BUNDLE_URL}/ml/generate-bundles`, req.body, {
      timeout: 30000,
    });

    const rawData = response.data;
    const rawBundles = Array.isArray(rawData?.bundles) ? rawData.bundles : [];

// Ambil daftar SKU yang benar-benar ada di tabel products
    const dbProductsRes = await db.query('SELECT sku_barcode FROM products');
    const validSkus = new Set(dbProductsRes.rows.map((p) => p.sku_barcode));

    // Saring hanya bundel yang semua item product_id-nya ada di database
    const validBundles = rawBundles.filter((bundle) => {
      const items = Array.isArray(bundle.items) ? bundle.items : [];
      if (items.length === 0) return false;
      return items.every((it) => {
        const sku = it.product_id || it.sku;
        return sku && validSkus.has(sku);
      });
    });

    // Pastikan setiap bundel punya id unik (BND-AI-...) & status awal
    const enrichedBundles = validBundles.map((bundle, index) => ({
      ...bundle,
      id: bundle.id || `BND-AI-${Date.now()}-${index + 1}`,
      status: bundle.status || 'pending_approval',
    }));

    const dataToSave = {
      ...rawData,
      bundles: enrichedBundles,
    };

    // Simpan ke tabel bundle_suggestions di Neon
    await db.query(
      'INSERT INTO bundle_suggestions (bundle_data) VALUES ($1)',
      [JSON.stringify(dataToSave)]
    );

    return res.status(200).json({
      status: 'success',
      data: dataToSave,
    });
  } catch (err) {
    return res.status(err.response?.status || 503).json({
      status: 'fail',
      message: 'Layanan AI Bundle-Clear gagal memproses permintaan.',
      railway_error: err.response?.data || err.message,
    });
  }
};

// GET /api/v1/ai/bundle-suggest/latest
const getLatestBundleSuggestion = async (req, res) => {
  try {
    const result = await db.query(
      'SELECT bundle_data, created_at FROM bundle_suggestions ORDER BY created_at DESC LIMIT 1'
    );

    if (result.rows.length === 0) {
      return res.status(200).json({
        status: 'success',
        data: null,
      });
    }

    return res.status(200).json({
      status: 'success',
      data: result.rows[0].bundle_data,
      created_at: result.rows[0].created_at,
    });
  } catch (err) {
    return res.status(500).json({
      status: 'fail',
      message: err.message,
    });
  }
};

// POST /api/v1/ai/discount-suggest
const getDiscountSuggestion = async (req, res) => {
  try {
    const response = await axios.post(`${AI_BUNDLE_URL}/predict/discount-suggest`, req.body, {
      timeout: 10000,
    });
    return res.status(200).json({
      status: 'success',
      data: response.data,
    });
  } catch (aiErr) {
    try {
      const midStockRes = await db.query(
        `SELECT id, sku_barcode, name AS product_name, unit_price AS normal_price, current_stock
         FROM products
         WHERE current_stock BETWEEN 15 AND 50 AND unit_price > 0
         ORDER BY current_stock DESC
         LIMIT 5`
      );
      
 let activeMap = {};
      try {
        await db.query(`
          CREATE TABLE IF NOT EXISTS active_discounts (
            discount_id VARCHAR(100) PRIMARY KEY,
            status VARCHAR(30) NOT NULL DEFAULT 'approved',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
          )
        `);
        const activeRes = await db.query(
          'SELECT discount_id, status FROM active_discounts'
        );
        activeRes.rows.forEach((row) => {
          activeMap[row.discount_id] = row.status;
        });
      } catch {}

      const discounts = midStockRes.rows.map((p) => {
        const discountPct = p.current_stock >= 35 ? 15 : 10;
        const normalPrice = Number(p.normal_price);
        const discountedPrice = Math.round(normalPrice * (1 - discountPct / 100));
        const discId = `DSC-${p.id}`;

        return {
          id: discId,
          product_id: p.id,
          sku_barcode: p.sku_barcode,
          product_name: p.product_name,
          current_stock: p.current_stock,
          normal_price: normalPrice,
          discount_pct: discountPct,
          discounted_price: discountedPrice,
          reason: `Stok di level pertengahan (${p.current_stock} pcs); diskon ${discountPct}% membantu mempercepat perputaran barang.`,
          status: activeMap[discId] || 'pending_approval',
        };
      });

      return res.status(200).json({
        status: 'success',
        data: { discounts },
      });
    } catch (dbErr) {
      return res.status(500).json({
        status: 'fail',
        message: dbErr.message,
      });
    }
  }
};

// POST /api/v1/ai/copilot
const askCopilot = async (req, res) => {
  const { prompt } = req.body;
  const userRole = req.body.user_role || req.user?.role || 'owner';
  const startTime = Date.now();

  try {
    const response = await axios.post(
      `${AI_COPILOT_URL}/genai/chat`,
      { prompt, message: prompt, role: userRole, user_role: userRole },
      {
        headers: {
          'X-API-Key': AI_API_KEY,
        },
        timeout: 30000,
      }
    );

    const responseTimeMs = Date.now() - startTime;
    const aiData = response.data;
    const detectedIntent = aiData.intent || 'general_query';
    const aiAnswer = aiData.reply || aiData.answer || aiData.response || JSON.stringify(aiData);

    await db.query(
      'INSERT INTO ai_copilot_logs (user_role, detected_intent, user_prompt, ai_response, response_time_ms) VALUES ($1, $2, $3, $4, $5)',
      [userRole, detectedIntent, prompt, aiAnswer, responseTimeMs]
    );

    return res.status(200).json({
      status: 'success',
      data: {
        reply: aiAnswer,
        answer: aiAnswer,
        intent: detectedIntent,
        response_time_ms: responseTimeMs,
      },
    });
  } catch (err) {
    return res.status(err.response?.status || 503).json({
      status: 'fail',
      message: 'Layanan AI Copilot gagal memproses permintaan.',
      railway_error: err.response?.data || err.message,
    });
  }
};

module.exports = {
  getStockForecast,
  getBundleSuggestion,
  getLatestBundleSuggestion,
  getDiscountSuggestion,
  askCopilot,
  copilotSchema,
};
