const PAGE_ORIGIN = 'https://yash2616.github.io';
const DISPATCH_URL = 'https://api.github.com/repos/yash2616/job-alert-schedule/actions/workflows/dismiss.yml/dispatches';

function reply(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      'Content-Type': 'application/json',
      'Cache-Control': 'no-store',
      'Access-Control-Allow-Origin': PAGE_ORIGIN,
      'Vary': 'Origin',
    },
  });
}

async function equalSecrets(left, right) {
  const encoder = new TextEncoder();
  const [a, b] = await Promise.all([
    crypto.subtle.digest('SHA-256', encoder.encode(left)),
    crypto.subtle.digest('SHA-256', encoder.encode(right)),
  ]);
  const x = new Uint8Array(a);
  const y = new Uint8Array(b);
  let mismatch = 0;
  for (let i = 0; i < x.length; i++) mismatch |= x[i] ^ y[i];
  return mismatch === 0;
}

export default {
  async fetch(request, env) {
    if (request.headers.get('Origin') !== PAGE_ORIGIN) return reply(403, { error: 'Forbidden' });
    if (request.method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: {
          'Access-Control-Allow-Origin': PAGE_ORIGIN,
          'Access-Control-Allow-Methods': 'POST, OPTIONS',
          'Access-Control-Allow-Headers': 'Content-Type',
          'Access-Control-Max-Age': '3600',
          'Vary': 'Origin',
        },
      });
    }
    if (request.method !== 'POST') return reply(405, { error: 'Method not allowed' });
    if ((request.headers.get('Content-Type') || '').split(';')[0] !== 'application/json') {
      return reply(415, { error: 'Expected JSON' });
    }
    if (Number(request.headers.get('Content-Length') || 0) > 2048) {
      return reply(413, { error: 'Request too large' });
    }
    let input;
    try { input = await request.json(); } catch { return reply(400, { error: 'Invalid JSON' }); }
    if (!/^[0-9a-f]{64}$/.test(input?.job_key || '') || typeof input?.password !== 'string') {
      return reply(400, { error: 'Invalid request' });
    }
    if (!env.JOB_DELETE || !env.GITHUB_DISPATCH_TOKEN) return reply(503, { error: 'Delete is not configured' });
    if (!(await equalSecrets(input.password, env.JOB_DELETE))) {
      return reply(401, { error: 'Incorrect password' });
    }
    const response = await fetch(DISPATCH_URL, {
      method: 'POST',
      headers: {
        'Accept': 'application/vnd.github+json',
        'Authorization': 'Bearer ' + env.GITHUB_DISPATCH_TOKEN,
        'Content-Type': 'application/json',
        'User-Agent': 'job-alert-delete',
        'X-GitHub-Api-Version': '2022-11-28',
      },
      body: JSON.stringify({ ref: 'main', inputs: { job_key: input.job_key } }),
    });
    if (response.status !== 204) return reply(502, { error: 'Could not queue deletion' });
    return reply(202, { status: 'queued' });
  },
};
