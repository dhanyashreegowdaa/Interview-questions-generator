/**
 * API client for the FastAPI backend.
 *
 * During development, Vite proxies all /api/* requests to http://127.0.0.1:8000
 * (configured in vite.config.ts), so we use relative URLs here.
 * No CORS issues, no hardcoded ports.
 */

// Re-export shared types so consumers can import from one place
export type { SkillQuestions, SkillEntry, ResumeQuestions } from "@/types/resume";

const BASE_URL = "";

// ── Upload result type ────────────────────────────────────────────────────────

export interface ResumeUploadResult {
  text: string; // normalized — reads resume_text (new backend) or text (old)
}

// ── Helpers ──────────────────────────────────────────────────────────────────

import type { ResumeQuestions } from "@/types/resume";

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const json = await res.json();
      detail = json.detail ?? json.error ?? detail;
    } catch {
      // ignore JSON parse errors
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

// ── API Functions ─────────────────────────────────────────────────────────────

/**
 * Step 1: Upload a PDF/DOCX resume.
 * New backend returns { resume_text, char_count, experience_level, ... }
 * Old backend returns { text: "..." }
 * We normalize both into { text }.
 */
export async function uploadResume(file: File): Promise<ResumeUploadResult> {
  const form = new FormData();
  form.append("file", file);

  const res = await fetch(`${BASE_URL}/api/upload-resume`, {
    method: "POST",
    body: form,
  });

  const raw = await handleResponse<Record<string, unknown>>(res);
  // Support both response shapes from old and new backend
  const text = (raw.resume_text ?? raw.text ?? "") as string;
  return { text };
}

/**
 * Step 2: Generate interview questions from the extracted resume text.
 * Backend GenerateQuestionsRequest model expects { "text": "..." }
 */
export async function generateQuestions(resumeText: string): Promise<ResumeQuestions> {
  const res = await fetch(`${BASE_URL}/api/generate-questions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: resumeText }),
  });

  return handleResponse<ResumeQuestions>(res);
}

/**
 * Combined convenience function used by the UI:
 * upload → extract → generate, all in one call.
 */
export async function processResume(file: File): Promise<ResumeQuestions> {
  const uploadResult = await uploadResume(file);
  return generateQuestions(uploadResult.text);
}
