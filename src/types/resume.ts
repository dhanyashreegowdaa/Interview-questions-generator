/**
 * Shared TypeScript types — mirror of backend Pydantic models.
 * Keep in sync with backend/app/models.py
 */

export interface SkillQuestions {
  basic: string[];
  intermediate: string[];
  advanced: string[];
  hardest: string[];
}

export interface SkillEntry {
  name: string;
  level?: string; // optional – backend may omit when using api_routes
  questions: SkillQuestions;
}

export interface ResumeQuestions {
  skills: SkillEntry[];
  project_questions: string[];
  hr_questions: string[];
}
