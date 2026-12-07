const express = require('express');
const router = express.Router();

const { verifyToken, authorizeRoles } = require('../middlewares/authMiddleware');
const { validateBody } = require('../middlewares/validateMiddleware');

const { login, loginSchema } = require('../controllers/authController');
const {
  getAllProducts,
  scanBarcode,
  updateProductStock,
  updateStockSchema,
} = require('../controllers/productController');
const {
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
  askCopilot,
  copilotSchema,
} = require('../controllers/aiController');

// Auth
router.post('/auth/login', validateBody(loginSchema), login);

// Products & Gudang
router.get('/products', verifyToken, getAllProducts);
router.get('/products/scan/:barcode', verifyToken, scanBarcode);
router.patch(
  '/products/:id/stock',
  verifyToken,
  authorizeRoles('gudang', 'owner'),
  validateBody(updateStockSchema),
  updateProductStock
);

// POS Transactions
router.post(
  '/transactions',
  verifyToken,
  authorizeRoles('kasir', 'owner'),
  validateBody(createTransactionSchema),
  createTransaction
);

// Owner Approvals
router.get(
  '/approvals/pending',
  verifyToken,
  authorizeRoles('owner'),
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
router.post('/ai/stock-forecast', verifyToken, authorizeRoles('owner', 'gudang'), getStockForecast);
router.post('/ai/bundle-suggest', verifyToken, authorizeRoles('owner'), getBundleSuggestion);
router.post('/ai/copilot', verifyToken, validateBody(copilotSchema), askCopilot);

module.exports = router;