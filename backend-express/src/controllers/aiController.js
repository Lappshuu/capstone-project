const axios = require('axios');
const Joi = require('joi');
const db = require('../config/db');

const AI_URL = process.env.AI_SERVICE_URL || 'http://localhost:8000';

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
    const response = await axios.post(`${AI_URL}/predict/stock-up`, req.body, {
      timeout: 15000,
    });
    return res.status(200).json({
      status: 'success',
      data: response.data,
    });
  } catch (err) {
    return res.status(503).json({
      status: 'fail',
      message: 'Layanan AI Smart Stock-Up sedang sibuk atau belum aktif. Silakan coba beberapa saat lagi.',
    });
  }
};

// POST /api/v1/ai/bundle-suggest
const getBundleSuggestion = async (req, res) => {
  try {
    const response = await axios.post(`${AI_URL}/predict/bundle-clear`, req.body, {
      timeout: 15000,
    });
    return res.status(200).json({
      status: 'success',
      data: response.data,
    });
  } catch (err) {
    return res.status(503).json({
      status: 'fail',
      message: 'Layanan AI Bundle-Clear sedang sibuk atau belum aktif. Silakan coba beberapa saat lagi.',
    });
  }
};

// POST /api/v1/ai/copilot
const askCopilot = async (req, res) => {
  const { prompt } = req.body;
  const userRole = req.body.user_role || req.user?.role || 'owner';
  const startTime = Date.now();

  try {
    const response = await axios.post(
      `${AI_URL}/copilot/chat`,
      { prompt, role: userRole, user_role: userRole },
      { timeout: 20000 }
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
    return res.status(503).json({
      status: 'fail',
      message: 'Layanan AI Copilot sedang sibuk, silakan coba beberapa saat lagi.',
    });
  }
};

module.exports = {
  getStockForecast,
  getBundleSuggestion,
  askCopilot,
  copilotSchema,
};