// Row shapes the dashboard reads. Kept in step with supabase/migrations.
export type ConsentLevel = "app_only" | "app_and_training" | "withdrawn";
export type AnswerType = "mcq" | "word" | "phrase" | "sentence";

export interface ClassRow {
  id: string;
  name: string;
  level: string;
  subject: string;
  created_at: string;
}

export interface LearnerProgress {
  learner_id: string;
  learner_code: string;
  class_id: string;
  consent_level: ConsentLevel;
  attempts: number;
  voice_attempts: number;
  first_try_rate: number | null;
  accuracy: number | null;
  tap_fallback_rate: number | null;
  flagged: number;
  last_active: string | null;
  adapter_version: number | null;
  wer_baseline: number | null;
  wer_current: number | null;
}

export interface AttemptRow {
  id: string;
  question_id: string;
  input_method: "voice" | "tap";
  recognition_tries: number;
  raw_transcript: string | null;
  confirmed_text: string | null;
  matched_option: string | null;
  asr_confidence: number | null;
  is_correct: boolean;
  audio_path: string | null;
  flagged: boolean;
  corrected_transcript: string | null;
  created_at: string;
  questions: { prompt: string } | null;
}

export interface AdapterRow {
  id: string;
  version: number;
  status: "candidate" | "active" | "rejected" | "retired";
  train_clips: number;
  eval_clips: number;
  wer_baseline: number | null;
  wer_previous: number | null;
  wer_candidate: number;
  decision_reason: string | null;
  created_at: string;
}

export interface TopicRow {
  id: string;
  name: string;
  level: string;
}
