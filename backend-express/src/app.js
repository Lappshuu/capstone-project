const express = require('express');
const cors = require('cors');
require('dotenv').config();

const db = require('./config/db');
const apiRoutes = require('./routes');

const app = express();
const PORT = process.env.PORT || 5000;

app.use(cors({ origin: process.env.CORS_ORIGIN || '*' }));
app.use(express.json());

// Endpoint Health Check
app.get('/api/v1/health', async (req, res) => {
  try {
    const result = await db.query('SELECT NOW() AS server_time');
    res.status(200).json({
      status: 'success',
      message: 'Server Express & Database Neon terhubung dengan baik!',
      data: { db_time: result.rows[0].server_time },
    });
  } catch (err) {
    res.status(500).json({
      status: 'fail',
      message: `Gagal terhubung ke database: ${err.message}`,
    });
  }
});

// Daftarkan seluruh rute API v1
app.use('/api/v1', apiRoutes);

// Handler 404 untuk endpoint yang tidak terdaftar
app.use((req, res) => {
  res.status(404).json({
    status: 'fail',
    message: `Endpoint ${req.method} ${req.originalUrl} tidak ditemukan.`,
  });
});

// Jalankan server secara lokal (di Vercel ditangani otomatis lewat module.exports)
if (process.env.NODE_ENV !== 'production') {
  app.listen(PORT, '0.0.0.0', () => {
    console.log(`Server Auto Cuan berjalan di port ${PORT}`);
  });
}

module.exports = app;