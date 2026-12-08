const express = require('express');
const { trace } = require('@opentelemetry/api');

const app = express();
app.use(express.json());

const FAILURE_RATE = parseFloat(process.env.FAILURE_RATE || '0.05');
const MIN_LATENCY_MS = parseInt(process.env.MIN_LATENCY_MS || '10', 10);
const MAX_LATENCY_MS = parseInt(process.env.MAX_LATENCY_MS || '80', 10);

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

app.post('/check', async (req, res) => {
  const latency = MIN_LATENCY_MS + Math.random() * (MAX_LATENCY_MS - MIN_LATENCY_MS);
  await sleep(latency);

  const span = trace.getActiveSpan();
  if (span) span.setAttribute('inventory.simulated_latency_ms', latency);

  if (Math.random() < FAILURE_RATE) {
    if (span) span.setAttribute('inventory.failure_injected', true);
    return res.status(500).json({ error: 'inventory_check_failed', reason: 'db_connection_error' });
  }

  res.status(200).json({ available: true, item: req.body.item || 'sku-unknown' });
});

app.get('/health', (req, res) => res.json({ status: 'ok', service: 'inventory-service' }));

const PORT = process.env.PORT || 3002;
app.listen(PORT, () => console.log(`inventory-service listening on port ${PORT}`));
