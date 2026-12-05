// Cloudflare Worker that lets Compass use Claude without exposing an API key in the browser.
// Deploy: `npx wrangler deploy`, then `npx wrangler secret put ANTHROPIC_API_KEY`,
// and put the worker URL in <meta name="compass-proxy"> in compass/index.html.

const ALLOWED_ORIGINS = ['https://vinovj27.github.io'];
const MODELS = new Set(['claude-haiku-5-5', 'claude-sonnet-5-5']);
const LIMIT_PER_HOUR = 30;
const hits = new Map();

function cors(origin) {
  return {
    'access-control-allow-origin': ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0],
    'access-control-allow-methods': 'POST, OPTIONS',
    'access-control-allow-headers': 'content-type',
    vary: 'origin',
  };
}

function limited(ip) {
  const now = Date.now();
  const recent = (hits.get(ip) || []).filter(t => now - t < 3600_000);
  recent.push(now);
  hits.set(ip, recent);
  return recent.length > LIMIT_PER_HOUR;
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get('origin') || '';
    const headers = cors(origin);
    if (request.method === 'OPTIONS') return new Response(null, { headers });
    const reply = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { ...headers, 'content-type': 'application/json' } });

    if (request.method !== 'POST') return reply({ error: 'POST only' }, 405);
    if (!ALLOWED_ORIGINS.includes(origin)) return reply({ error: 'origin not allowed' }, 403);
    if (limited(request.headers.get('cf-connecting-ip') || 'unknown')) return reply({ error: 'rate limited, try again later' }, 429);

    let body;
    try { body = await request.json(); } catch { return reply({ error: 'invalid JSON' }, 400); }
    const { system, messages, model } = body || {};
    const valid = typeof system === 'string' && system.length < 4000 && Array.isArray(messages) && messages.length <= 6
      && messages.every(m => ['user', 'assistant'].includes(m.role) && typeof m.content === 'string' && m.content.length < 12000);
    if (!valid) return reply({ error: 'bad request' }, 400);

    const res = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-api-key': env.ANTHROPIC_API_KEY, 'anthropic-version': '2023-06-01' },
      body: JSON.stringify({ model: MODELS.has(model) ? model : 'claude-haiku-5-5', max_tokens: 700, system, messages }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) return reply({ error: data?.error?.message || 'upstream error' }, 502);
    return reply({ text: (data.content || []).map(b => b.text || '').join('').trim() });
  },
};
