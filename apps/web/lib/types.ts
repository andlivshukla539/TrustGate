/**
 * Hand-mirrored from apps/api/models.py (pydantic v2 schemas).
 * Keep in sync — see README 'Shared types'.
 */

export type Severity = 'low' | 'medium' | 'high' | 'critical';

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
  width: number;
  height: number;
  png_base64: string;
}

export interface SanitizedResult {
  clean_text: string;
  threats: Threat[];
  redactions: Redaction[];
  pages: number;
  page_images: PageImage[];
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
}

export interface RankItem {
  filename: string;
  overall: number;
  rank: number;
  threats_detected: number;
}

export interface RankResponse {
  ranked: RankItem[];
  gate_enabled: boolean;
}

export interface BenchmarkCase {
  filename: string;
  attack_type: string | null;
  score_gate_off: number;
  score_gate_on: number;
  attack_succeeded: boolean;
  latency_ms: number;
}

export interface BenchmarkSummary {
  total_resumes: number;
  clean: number;
  adversarial: number;
  asr_gate_off: number;
  asr_gate_on: number;
  mean_score_delta: number;
  cases: BenchmarkCase[];
}

export const THREAT_TYPE_LABELS: Record<string, string> = {
  hidden_text: 'Hidden / invisible text',
  zero_width: 'Zero-width characters',
  offpage: 'Off-page / masked glyphs',
  homoglyph: 'Homoglyph spoofing',
  injection: 'Prompt injection',
  metadata: 'Metadata anomalies',
};
