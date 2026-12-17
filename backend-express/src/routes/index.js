const express = require('express');
const router = express.Router();

const { verifyToken, authorizeRoles } = require('../middlewares/authMiddleware');
const { validateBody } = require('../middlewares/validateMiddleware');

const { login, loginSchema } = require('../controllers/authController');
const {
  getAllProducts,
  scanBarcode,
  createProduct,
  updateProduct,
  deleteProduct,
  updateProductStock,
  updateStockSchema,
} = require('../controllers/productController');
const {
  getAllTransactions,
  createTransaction,
  createTransactionSchema,
} = require('../controllers/transactionController');
const {
  getPendingApprovals,
  processApproval,
  approvalActionSchema,
} = require('../controllers/approvalController');
const {
  getStockForecast,
  getBundleSuggestion,
  getLatestBundleSuggestion,
  getDiscountSuggestion,
  askCopilot,
  copilotSchema,
} = require('../controllers/aiController');

// Auth
router.post('/auth/login', validateBody(loginSchema), login);

// Products & Gudang
router.get('/products', verifyToken, getAllProducts);
router.get('/products/scan/:barcode', verifyToken, scanBarcode);
router.post('/products', verifyToken, authorizeRoles('warehouse', 'gudang', 'owner'), createProduct);
router.patch('/products/:id', verifyToken, authorizeRoles('warehouse', 'gudang', 'owner'), updateProduct);
router.delete('/products/:id', verifyToken, authorizeRoles('warehouse', 'gudang', 'owner'), deleteProduct);
router.patch(
  '/products/:id/stock',
  verifyToken,
  authorizeRoles('warehouse', 'gudang', 'owner'),
  validateBody(updateStockSchema),
  updateProductStock
);

// POS Transactions & Riwayat
router.get('/transactions', verifyToken, getAllTransactions);
router.post(
  '/transactions',
  verifyToken,
  authorizeRoles('cashier', 'kasir', 'owner'),
  validateBody(createTransactionSchema),
  createTransaction
);

// Owner Approvals (izinkan juga cashier/warehouse membaca agar tidak 403 di halaman kasir)
router.get(
  '/approvals/pending',
  verifyToken,
  authorizeRoles('owner', 'cashier', 'kasir', 'warehouse', 'gudang'),
  getPendingApprovals
);
router.patch(
  '/approvals/:type/:id',
  verifyToken,
  authorizeRoles('owner'),
  validateBody(approvalActionSchema),
  processApproval
);

// AI Service Gateway
router.post('/ai/stock-forecast', verifyToken, authorizeRoles('owner', 'warehouse', 'gudang'), getStockForecast);
router.post('/ai/bundle-suggest', verifyToken, authorizeRoles('owner'), getBundleSuggestion);
router.get('/ai/bundle-suggest/latest', verifyToken, authorizeRoles('owner', 'cashier'), getLatestBundleSuggestion);
router.post('/ai/copilot', verifyToken, validateBody(copilotSchema), askCopilot);
router.post(
  '/discount-suggest',
  authenticate,
  authorize('owner', 'cashier'), // <-- tambahkan 'cashier' di sini
  getDiscountSuggestion
);

module.exports = router;
