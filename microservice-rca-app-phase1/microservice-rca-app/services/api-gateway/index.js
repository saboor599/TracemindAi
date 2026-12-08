const express = require('express');
const axios = require('axios');

const app = express();
app.use(express.json());

const ORDER_SERVICE_URL = process.env.ORDER_SERVICE_URL || 'http://order-service:8001';

// Entry point of the whole demo call chain:
// client -> api-gateway -> order-service -> inventory-service
//                                         -> payment-service
//                                         -> notification-service
app.post('/checkout', async (req, res) => {
  try {
    const response = await axios.post(`${ORDER_SERVICE_URL}/orders`, req.body, { timeout: 5000 });
    res.status(200).json(response.data);
  } catch (err) {
    const status = err.response ? err.response.status : 502;
    const detail = err.response ? err.response.data : err.message;
    console.error('checkout failed:', detail);
    res.status(status).json({ error: 'checkout_failed', detail });
  }
});

app.get('/health', (req, res) => res.json({ status: 'ok', service: 'api-gateway' }));

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => console.log(`api-gateway listening on port ${PORT}`));
