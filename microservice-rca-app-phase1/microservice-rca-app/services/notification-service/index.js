const express = require('express');

const app = express();
app.use(express.json());

const FAILURE_RATE = parseFloat(process.env.FAILURE_RATE || '0.05');
const MIN_LATENCY_MS = parseInt(process.env.MIN_LATENCY_MS || '10', 10);
const MAX_LATENCY_MS = parseInt(process.env.MAX_LATENCY_MS || '50', 10);

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

app.post('/notify', async (req, res) => {
  const latency = MIN_LATENCY_MS + Math.random() * (MAX_LATENCY_MS - MIN_LATENCY_MS);
  await sleep(latency);

  if (Math.random() < FAILURE_RATE) {
    return res.status(500).json({ error: 'notification_dispatch_failed' });
  }

  res.status(200).json({ status: 'notified', item: req.body.item || 'sku-unknown' });
});

app.get('/health', (req, res) => res.json({ status: 'ok', service: 'notification-service' }));

const PORT = process.env.PORT || 3004;
app.listen(PORT, () => console.log(`notification-service listening on port ${PORT}`));
