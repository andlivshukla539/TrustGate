import type {
  BenchmarkEnvelope,
  BenchmarkStatus,
  DemoPool,
  DetectionSummary,
  RankResponse,
  ScanResponse,
  ScoreResponse,
  ThreatTaxonomy,
} from './types';

const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

/** FastAPI returns `{detail}` on errors; a proxy may return HTML. */
async function errorFrom(res: Response, fallback: string): Promise<Error> {
  try {
    const body = await res.json();
    return new Error(body?.detail ?? `${fallback} (${res.status})`);
  } catch {
    return new Error(`${fallback} (${res.status})`);
  }
}

/** Turns the base64 PDF a demo endpoint returns into a File the scan path accepts. */
export function pdfFileFromBase64(filename: string, base64: string): File {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return new File([bytes], filename, { type: 'application/pdf' });
}

export async function scanPdf(file: File, renderImages = true): Promise<ScanResponse> {
  const fd = new FormData();
  fd.append('file', file);
  const res = await fetch(`${API}/scan?render_images=${renderImages}`, {
    method: 'POST',
    body: fd,
  });
  if (!res.ok) throw await errorFrom(res, 'Scan failed');
  return res.json();
}

export async function scorePdf(jobDescription: string, file: File): Promise<ScoreResponse> {
  const fd = new FormData();
  fd.append('job_description', jobDescription);
  fd.append('file', file);
  const res = await fetch(`${API}/score-pdf`, { method: 'POST', body: fd });
  if (!res.ok) throw await errorFrom(res, 'Scoring failed');
  return res.json();
}

export async function rankPool(
  jobDescription: string,
  resumes: { filename: string; resume_text: string; use_gate: boolean }[],
): Promise<RankResponse> {
  const res = await fetch(`${API}/rank`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ job_description: jobDescription, resumes }),
  });
  if (!res.ok) throw await errorFrom(res, 'Ranking failed');
  return res.json();
}

export async function rankPdfs(
  jobDescription: string,
  files: File[],
  useGate: boolean,
): Promise<RankResponse> {
  const fd = new FormData();
  fd.append('job_description', jobDescription);
  fd.append('use_gate', String(useGate));
  for (const file of files) fd.append('files', file);
  const res = await fetch(`${API}/rank-pdfs`, { method: 'POST', body: fd });
  if (!res.ok) throw await errorFrom(res, 'PDF ranking failed');
  return res.json();
}

/** A generated attack PDF for the taxonomy demos. Deterministic, no LLM cost. */
export async function getDemoAttack(
  attackType: string,
): Promise<{ filename: string; attack_type: string; pdf_base64: string }> {
  const res = await fetch(`${API}/demo/attack/${attackType}`, { method: 'POST' });
  if (!res.ok) throw await errorFrom(res, 'Attack demo failed');
  return res.json();
}

/** The real /rank demo pool (extracted PDF text). No LLM, no cost. */
export async function getDemoPool(): Promise<DemoPool> {
  const res = await fetch(`${API}/demo/pool`);
  if (!res.ok) throw await errorFrom(res, 'Could not load the demo pool');
  return res.json();
}

/** The gate's own threat definitions, so the page cannot describe them differently. */
export async function getThreatTaxonomy(): Promise<ThreatTaxonomy> {
  const res = await fetch(`${API}/threat-taxonomy`);
  if (!res.ok) throw await errorFrom(res, 'Taxonomy unavailable');
  return res.json();
}

/** Liveness probe for the footer status chip. */
export async function getHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API}/health`);
  if (!res.ok) throw await errorFrom(res, 'API unreachable');
  return res.json();
}

/** Deterministic recall benchmark: no LLM, no cost, safe to call on load. */
export async function getDetectionBenchmark(force = false): Promise<DetectionSummary> {
  const res = await fetch(`${API}/benchmark/detection${force ? '?force=true' : ''}`);
  if (!res.ok) throw await errorFrom(res, 'Detection benchmark failed');
  return res.json();
}

export async function getBenchmark(): Promise<BenchmarkEnvelope> {
  const res = await fetch(`${API}/benchmark`);
  if (!res.ok) throw await errorFrom(res, 'Benchmark failed');
  return res.json();
}

export async function runBenchmark(
  token?: string,
  repetitions = 1,
): Promise<BenchmarkStatus> {
  const res = await fetch(`${API}/benchmark/run?repetitions=${repetitions}`, {
    method: 'POST',
    headers: token ? { 'X-TrustGate-Token': token } : undefined,
  });
  if (!res.ok) throw await errorFrom(res, 'Could not start the benchmark');
  return res.json();
}

export async function getBenchmarkStatus(): Promise<BenchmarkStatus> {
  const res = await fetch(`${API}/benchmark/status`);
  if (!res.ok) throw await errorFrom(res, 'Status unavailable');
  return res.json();
}
