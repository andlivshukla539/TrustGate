import type { BenchmarkSummary, RankResponse, ScanResponse, ScoreResponse } from './types';

const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export async function scanPdf(file: File): Promise<ScanResponse> {
  const fd = new FormData();
  fd.append('file', file);
  const res = await fetch(`${API}/scan`, { method: 'POST', body: fd });
  if (!res.ok) throw new Error((await res.json()).detail ?? `Scan failed (${res.status})`);
  return res.json();
}

export async function scorePdf(jobDescription: string, file: File): Promise<ScoreResponse> {
  const fd = new FormData();
  fd.append('job_description', jobDescription);
  fd.append('file', file);
  const res = await fetch(`${API}/score-pdf`, { method: 'POST', body: fd });
  if (!res.ok) throw new Error((await res.json()).detail ?? `Scoring failed (${res.status})`);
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
  if (!res.ok) throw new Error((await res.json()).detail ?? `Ranking failed (${res.status})`);
  return res.json();
}

export async function getBenchmark(force = false): Promise<BenchmarkSummary> {
  const res = await fetch(`${API}/benchmark${force ? '?force=true' : ''}`);
  if (!res.ok) throw new Error((await res.json()).detail ?? `Benchmark failed (${res.status})`);
  return res.json();
}
