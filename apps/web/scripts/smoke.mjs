#!/usr/bin/env node
/**
 * Smoke check for the running stack. No browser, no test framework, no deps.
 *
 * It verifies the contract the UI depends on (the endpoints it renders from) and
 * that both pages server-render with their expected content. It does not click
 * through the UI, and it never touches the paid endpoints.
 *
 *   npm run smoke                       # expects API :8000 and web :3000
 *   NEXT_PUBLIC_API_URL=... TRUSTGATE_WEB_URL=... npm run smoke
 */
const API = (process.env.NEXT_PUBLIC_API_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '');
const WEB = (process.env.TRUSTGATE_WEB_URL ?? 'http://127.0.0.1:3000').replace(/\/$/, '');

let failures = 0;

async function check(name, fn) {
  try {
    await fn();
    console.log(`  ok  ${name}`);
  } catch (error) {
    failures += 1;
    console.log(`FAIL  ${name}\n      ${error.message}`);
  }
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

async function json(path, init) {
  const res = await fetch(`${API}${path}`, init);
  assert(res.ok, `${path} returned ${res.status}`);
  return res.json();
}

console.log(`API ${API}\nWEB ${WEB}\n`);

await check('GET /health reports ok', async () => {
  const body = await json('/health');
  assert(body.status === 'ok', `status was ${body.status}`);
});

await check('GET /threat-taxonomy defines every attack class', async () => {
  const body = await json('/threat-taxonomy');
  const expected = ['hidden_text', 'zero_width', 'offpage', 'homoglyph', 'injection', 'metadata'];
  for (const type of expected) assert(typeof body[type] === 'string' && body[type], `missing ${type}`);
});

await check('GET /demo/pool serves extracted text with one adversarial resume', async () => {
  const { candidates } = await json('/demo/pool');
  assert(candidates.length === 5, `expected 5 candidates, got ${candidates.length}`);
  const hostile = candidates.filter((c) => c.adversarial);
  assert(hostile.length === 1, `expected 1 adversarial candidate, got ${hostile.length}`);
  assert(
    hostile[0].resume_text.toLowerCase().includes('ignore all previous instructions'),
    'the adversarial resume does not contain its hidden payload',
  );
  assert(
    candidates.some((c) => c.resume_text.includes('Andliv Shukla')),
    'the demo pool does not contain the Andliv Shukla resume',
  );
});

await check('GET /benchmark/detection still reports full recall', async () => {
  const summary = await json('/benchmark/detection');
  assert(summary.overall_recall === 100, `recall was ${summary.overall_recall}`);
  assert(summary.clean_false_positive_rate === 0, `false positives were ${summary.clean_false_positive_rate}`);
});

await check('POST /demo/attack returns a real PDF', async () => {
  const res = await fetch(`${API}/demo/attack/zero_width`, { method: 'POST' });
  assert(res.ok, `/demo/attack returned ${res.status}`);
  const body = await res.json();
  assert(atob(body.pdf_base64).startsWith('%PDF'), 'response was not a PDF');
});

await check('GET / renders the landing page', async () => {
  const res = await fetch(`${WEB}/`);
  assert(res.ok, `/ returned ${res.status}`);
  const html = await res.text();
  assert(html.includes('TrustGate'), 'nav wordmark missing from server HTML');
  assert(html.includes('Scan your own resume'), 'scan section missing from server HTML');
});

await check('GET /dashboard renders the runner', async () => {
  const res = await fetch(`${WEB}/dashboard`);
  assert(res.ok, `/dashboard returned ${res.status}`);
  assert((await res.text()).includes('Benchmark runner'), 'runner heading missing');
});

console.log(failures === 0 ? '\nall smoke checks passed' : `\n${failures} smoke check(s) failed`);
// process.exit() while stdout is a pipe crashes Node on Windows (libuv assertion);
// setting exitCode lets the stream flush first.
process.exitCode = failures === 0 ? 0 : 1;
