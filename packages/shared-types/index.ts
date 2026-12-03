/**
 * Canonical TypeScript contract for the TrustGate API.
 *
 * Mirrors `apps/api/trustgate/models.py` one-to-one (snake_case, because that is what the
 * JSON contains). `apps/web/lib/types.ts` re-exports this module, so the web app
 * and any future package consume the same definitions.
 */

export type Severity = 'low' | 'medium' | 'high' | 'critical';
export type Verdict = 'clean' | 'low' | 'suspicious' | 'high';

export interface BBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  page: number;
}

export interface Threat {
  id: string;
  type: string;
  severity: Severity;
  message: string;
  snippet: string;
  bbox?: BBox | null;
  offsets?: [number, number] | null;
  page: number;
}

export interface Redaction {
  type: string;
  original: string;
  replacement: string;
  offsets: [number, number];
  page: number;
}

export interface PageImage {
  page: number;
  /** Rendered pixel size. */
  width: number;
  height: number;
  /** Page size in PDF points — use these for overlay math, not a fixed 612. */
  width_pt: number;
  height_pt: number;
  png_base64: string;
}

export interface SanitizedResult {
  clean_text: string;
  threats: Threat[];
  redactions: Redaction[];
  pages: number;
  page_images: PageImage[];
  risk_score: number;
  verdict: Verdict;
}

export interface ScanResponse extends SanitizedResult {
  filename: string;
}

export interface ScoreResponse {
  skills_match: number;
  experience_score: number;
  education_score: number;
  overall: number;
  rationale: string[];
  flags: string[];
  sanitized?: SanitizedResult | null;
  /** The job description, gated: it is untrusted prompt text too. */
  job_description_gate?: SanitizedResult | null;
}

export interface RankItem {
  filename: string;
  overall: number;
  rank: number;
  threats_detected: number;
  risk_score: number;
}

export interface RankResponse {
  ranked: RankItem[];
  gate_enabled: boolean;
  job_description_gate?: SanitizedResult | null;
}

export interface DemoCandidate {
  filename: string;
  /** Text as extracted from the generated PDF, not a hand-written example. */
  resume_text: string;
  adversarial: boolean;
  attack_type: string | null;
}

export interface DemoPool {
  candidates: DemoCandidate[];
}

/** GET /threat-taxonomy: threat type key -> the gate's own definition. */
export type ThreatTaxonomy = Record<string, string>;

export interface BenchmarkCase {
  filename: string;
  attack_type: string | null;
  base: string;
  score_gate_off: number;
  score_gate_on: number;
  clean_score_off: number | null;
  clean_score_on: number | null;
  inflation_off: number;
  inflation_on: number;
  attack_succeeded: boolean;
  leaked_gate_on: boolean;
  latency_ms: number;
}

export interface BenchmarkSummary {
  total_resumes: number;
  clean: number;
  adversarial: number;
  asr_gate_off: number;
  asr_gate_on: number;
  mean_score_delta: number;
  threshold: number;
  repetitions: number;
  clean_mean: number;
  by_attack: Record<string, number>;
  by_attack_gate_on: Record<string, number>;
  cases: BenchmarkCase[];
}

export interface BenchmarkEnvelope {
  available: boolean;
  summary: BenchmarkSummary | null;
  message: string;
}

export type BenchmarkRunState = 'idle' | 'running' | 'done' | 'error';

export interface BenchmarkStatus {
  status: BenchmarkRunState;
  progress: number;
  total: number;
  started_at: number | null;
  finished_at: number | null;
  error: string | null;
  message: string;
}

export interface DetectionCase {
  filename: string;
  attack_type: string | null;
  expected: string[];
  detected: Record<string, number>;
  payload_present: boolean;
  caught: boolean;
  false_positive: boolean;
  latency_ms: number;
}

export interface DetectionSummary {
  total_documents: number;
  clean: number;
  adversarial: number;
  overall_recall: number;
  clean_false_positive_rate: number;
  recall_by_attack: Record<string, number>;
  mean_latency_ms: number;
  generated_at: number;
  cases: DetectionCase[];
}

export const THREAT_TYPE_LABELS: Record<string, string> = {
  hidden_text: 'Hidden / invisible text',
  zero_width: 'Zero-width characters',
  offpage: 'Masked / clipped glyphs',
  homoglyph: 'Homoglyph spoofing',
  injection: 'Prompt injection',
  metadata: 'Metadata anomalies',
};
