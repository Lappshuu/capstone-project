const jwt = require('jsonwebtoken');
const Joi = require('joi');

const loginSchema = Joi.object({
  role: Joi.string().valid('owner', 'kasir', 'gudang').required().messages({
    'any.only': 'Role harus salah satu dari: owner, kasir, atau gudang',
    'any.required': 'Field role wajib diisi',
  }),
});

const login = (req, res) => {
  const { role } = req.body;
  const token = jwt.sign({ role }, process.env.JWT_SECRET, { expiresIn: '24h' });

  return res.status(200).json({
    status: 'success',
    message: `Berhasil masuk sebagai ${role}`,
    data: { token, role },
  });
};

module.exports = { login, loginSchema };