const validateBody = (schema) => {
  return (req, res, next) => {
    const { error, value } = schema.validate(req.body, { abortEarly: false });
    if (error) {
      const errorMessages = error.details.map((detail) => detail.message).join(', ');
      return res.status(400).json({
        status: 'fail',
        message: `Validasi gagal: ${errorMessages}`,
      });
    }
    req.body = value;
    next();
  };
};

module.exports = { validateBody };