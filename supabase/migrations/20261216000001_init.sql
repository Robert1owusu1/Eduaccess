-- =============================================================================
-- EduAccess — initial schema
-- -----------------------------------------------------------------------------
-- Design rules enforced here (not just in app code):
--   1. Learners are identified by codes, never full names.
--   2. Teachers only ever see their own classes and learners (RLS).
--   3. Learners never see correct answers before answering (answers live in a
--      separate table; grading happens server-side in submit_attempt()).
--   4. Audio may only be stored when the guardian consented to training use.
--   5. Speech recognition never decides correctness; grading uses the text the
--      learner CONFIRMED, compared against the answer key in the database.
--   6. Exactly one active speech adapter per learner; promotion is audited.
-- =============================================================================

create extension if not exists pgcrypto;

create schema if not exists app;
grant usage on schema app to authenticated, service_role;

-- -----------------------------------------------------------------------------
-- Enumerations
-- -----------------------------------------------------------------------------
create type public.user_role      as enum ('teacher', 'learner', 'admin');
create type public.consent_level  as enum ('app_only', 'app_and_training', 'withdrawn');
create type public.answer_type    as enum ('mcq', 'word', 'phrase', 'sentence');
create type public.input_method   as enum ('voice', 'tap');
create type public.adapter_status as enum ('candidate', 'active', 'rejected', 'retired');

-- -----------------------------------------------------------------------------
-- Profiles (1:1 with auth.users)
-- -----------------------------------------------------------------------------
create table public.profiles (
  id           uuid primary key references auth.users (id) on delete cascade,
  role         public.user_role not null,
  display_name text not null check (char_length(display_name) between 1 and 80),
  created_at   timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- Classes and learners
-- -----------------------------------------------------------------------------
create table public.classes (
  id          uuid primary key default gen_random_uuid(),
  teacher_id  uuid not null references public.profiles (id) on delete cascade,
  name        text not null check (char_length(name) between 1 and 80),   -- e.g. "Basic 5 Gold"
  subject     text not null default 'Computing',
  level       text not null check (level in ('B4', 'B5', 'B6', 'JHS1', 'JHS2', 'JHS3')),
  created_at  timestamptz not null default now()
);
create index classes_teacher_idx on public.classes (teacher_id);

create table public.learners (
  id                  uuid primary key references public.profiles (id) on delete cascade,
  class_id            uuid not null references public.classes (id) on delete restrict,
  learner_code        text not null unique check (learner_code ~ '^[A-Z0-9-]{3,16}$'),
  consent_level       public.consent_level not null default 'app_only',
  consent_recorded_at timestamptz,
  consent_recorded_by uuid references public.profiles (id),
  support_notes       text check (char_length(support_notes) <= 500), -- e.g. "prefers tap after 1 try"; no diagnoses
  active              boolean not null default true,
  created_at          timestamptz not null default now()
);
create index learners_class_idx on public.learners (class_id);

-- -----------------------------------------------------------------------------
-- Content
-- -----------------------------------------------------------------------------
create table public.topics (
  id       uuid primary key default gen_random_uuid(),
  subject  text not null default 'Computing',
  level    text not null,
  name     text not null,
  keywords text[] not null default '{}',       -- topic-wide vocabulary used for ASR biasing
  unique (subject, level, name)
);

-- Learner-visible part of a question. NO answers here.
create table public.questions (
  id          uuid primary key default gen_random_uuid(),
  topic_id    uuid not null references public.topics (id) on delete cascade,
  answer_type public.answer_type not null,
  prompt      text not null check (char_length(prompt) between 3 and 400),
  options     jsonb,                            -- [{"key":"A","text":"Keyboard"}, ...] for mcq
  position    int not null default 0,
  active      boolean not null default true,
  created_at  timestamptz not null default now(),
  constraint mcq_needs_options check (
    (answer_type = 'mcq' and jsonb_typeof(options) = 'array' and jsonb_array_length(options) between 2 and 5)
    or (answer_type <> 'mcq' and options is null)
  )
);
create index questions_topic_idx on public.questions (topic_id, position);

-- Teacher/service-only part of a question.
create table public.question_answers (
  question_id      uuid primary key references public.questions (id) on delete cascade,
  answer_key       text,                        -- mcq option key, e.g. "B"
  answer_text      text not null,               -- canonical answer, e.g. "input device"
  accepted_answers text[] not null default '{}',-- extra accepted forms, already lower-case
  explanation      text not null default ''
);

create table public.assignments (
  id          uuid primary key default gen_random_uuid(),
  class_id    uuid not null references public.classes (id) on delete cascade,
  topic_id    uuid not null references public.topics (id) on delete cascade,
  created_at  timestamptz not null default now(),
  unique (class_id, topic_id)
);

-- -----------------------------------------------------------------------------
-- Speech adapters (per-learner LoRA versions)
-- -----------------------------------------------------------------------------
create table public.adapters (
  id               uuid primary key default gen_random_uuid(),
  learner_id       uuid not null references public.learners (id) on delete cascade,
  version          int  not null check (version > 0),
  base_model       text not null,               -- e.g. "openai/whisper-small"
  storage_path     text not null,               -- path in the "adapters" bucket
  train_clips      int  not null check (train_clips >= 0),
  eval_clips       int  not null check (eval_clips >= 0),
  wer_baseline     numeric(6,4),                -- base model, no adapter, on held-out clips
  wer_previous     numeric(6,4),                -- currently active adapter on the same clips
  wer_candidate    numeric(6,4) not null,       -- this adapter on the same clips
  status           public.adapter_status not null default 'candidate',
  decision_reason  text,
  created_at       timestamptz not null default now(),
  promoted_at      timestamptz,
  unique (learner_id, version)
);
create unique index adapters_one_active_per_learner
  on public.adapters (learner_id) where status = 'active';

-- -----------------------------------------------------------------------------
-- Attempts
-- -----------------------------------------------------------------------------
create table public.attempts (
  id                   uuid primary key default gen_random_uuid(),
  learner_id           uuid not null references public.learners (id) on delete cascade,
  question_id          uuid not null references public.questions (id) on delete cascade,
  input_method         public.input_method not null,
  recognition_tries    smallint not null default 1 check (recognition_tries between 0 and 10),
  raw_transcript       text,                    -- what the model heard (voice only)
  confirmed_text       text,                    -- what the learner confirmed / tapped
  matched_option       text,                    -- mcq key chosen
  asr_confidence       real check (asr_confidence between 0 and 1),
  adapter_id           uuid references public.adapters (id) on delete set null,
  is_correct           boolean not null,
  audio_path           text,                    -- recordings bucket; only with training consent
  latency_ms           int check (latency_ms >= 0),
  flagged              boolean not null default false,
  corrected_transcript text,                    -- teacher's correction of raw_transcript
  reviewed_by          uuid references public.profiles (id),
  reviewed_at          timestamptz,
  client_created_at    timestamptz,
  created_at           timestamptz not null default now()
);
create index attempts_learner_idx  on public.attempts (learner_id, created_at desc);
create index attempts_question_idx on public.attempts (question_id);
create index attempts_flagged_idx  on public.attempts (learner_id) where flagged;

-- =============================================================================
-- Helper functions (SECURITY DEFINER to avoid RLS recursion)
-- =============================================================================
create or replace function app.current_role() returns public.user_role
language sql stable security definer set search_path = public as $$
  select role from public.profiles where id = auth.uid()
$$;

create or replace function app.is_class_teacher(p_class uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.classes c where c.id = p_class and c.teacher_id = auth.uid())
$$;

create or replace function app.teaches_learner(p_learner uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.learners l join public.classes c on c.id = l.class_id
    where l.id = p_learner and c.teacher_id = auth.uid()
  )
$$;

create or replace function app.learner_can_see_topic(p_topic uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.learners l join public.assignments a on a.class_id = l.class_id
    where l.id = auth.uid() and l.active and a.topic_id = p_topic
  )
$$;

create or replace function app.normalize_answer(t text) returns text
language sql immutable as $$
  select btrim(regexp_replace(regexp_replace(lower(coalesce(t, '')), '[^a-z0-9 ]', ' ', 'g'), '\s+', ' ', 'g'))
$$;

-- Storage paths are untrusted text; only treat them as a learner id if they are a uuid.
create or replace function app.teaches_learner_path(p_folder text) returns boolean
language sql stable security definer set search_path = public as $$
  select case
    when p_folder ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
      then app.teaches_learner(p_folder::uuid)
    else false
  end
$$;

grant execute on all functions in schema app to authenticated, service_role;

-- New auth users get a profile. Role comes from app_metadata, which only the
-- service role can set; self sign-ups are always teachers, never admins.
create or replace function app.on_auth_user_created() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  v_role public.user_role := coalesce((new.raw_app_meta_data ->> 'role')::public.user_role, 'teacher');
begin
  insert into public.profiles (id, role, display_name)
  values (
    new.id,
    v_role,
    coalesce(nullif(new.raw_user_meta_data ->> 'display_name', ''),
             nullif(new.raw_app_meta_data ->> 'learner_code', ''),
             split_part(coalesce(new.email, 'user'), '@', 1)));
  return new;
end $$;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function app.on_auth_user_created();

-- =============================================================================
-- Row Level Security
-- =============================================================================
alter table public.profiles         enable row level security;
alter table public.classes          enable row level security;
alter table public.learners         enable row level security;
alter table public.topics           enable row level security;
alter table public.questions        enable row level security;
alter table public.question_answers enable row level security;
alter table public.assignments      enable row level security;
alter table public.adapters         enable row level security;
alter table public.attempts         enable row level security;

-- profiles
create policy profiles_self_read on public.profiles for select to authenticated
  using (id = auth.uid() or app.teaches_learner(id));
create policy profiles_self_update on public.profiles for update to authenticated
  using (id = auth.uid()) with check (id = auth.uid());

-- classes
create policy classes_teacher_all on public.classes for all to authenticated
  using (teacher_id = auth.uid())
  with check (teacher_id = auth.uid() and app.current_role() = 'teacher');
create policy classes_learner_read on public.classes for select to authenticated
  using (exists (select 1 from public.learners l where l.id = auth.uid() and l.class_id = classes.id));

-- learners (creation goes through the dashboard server using the service role)
create policy learners_teacher_read on public.learners for select to authenticated
  using (app.is_class_teacher(class_id));
create policy learners_teacher_update on public.learners for update to authenticated
  using (app.is_class_teacher(class_id)) with check (app.is_class_teacher(class_id));
create policy learners_self_read on public.learners for select to authenticated
  using (id = auth.uid());

-- topics & questions: teachers read all; learners read assigned topics only
create policy topics_read on public.topics for select to authenticated
  using (app.current_role() in ('teacher', 'admin') or app.learner_can_see_topic(id));
create policy questions_read on public.questions for select to authenticated
  using (active and (app.current_role() in ('teacher', 'admin') or app.learner_can_see_topic(topic_id)));
create policy answers_teacher_read on public.question_answers for select to authenticated
  using (app.current_role() in ('teacher', 'admin'));

-- assignments
create policy assignments_teacher_all on public.assignments for all to authenticated
  using (app.is_class_teacher(class_id)) with check (app.is_class_teacher(class_id));
create policy assignments_learner_read on public.assignments for select to authenticated
  using (exists (select 1 from public.learners l where l.id = auth.uid() and l.class_id = assignments.class_id));

-- adapters: teachers read their learners'; writes are service-role only
create policy adapters_teacher_read on public.adapters for select to authenticated
  using (app.teaches_learner(learner_id));

-- attempts: learners read their own (inserts only via submit_attempt);
-- teachers read and review their learners'
create policy attempts_learner_read on public.attempts for select to authenticated
  using (learner_id = auth.uid());
create policy attempts_teacher_read on public.attempts for select to authenticated
  using (app.teaches_learner(learner_id));
create policy attempts_teacher_review on public.attempts for update to authenticated
  using (app.teaches_learner(learner_id)) with check (app.teaches_learner(learner_id));

-- Column-level privileges: teachers can only touch review columns.
revoke insert, update, delete on public.attempts from authenticated, anon;
grant select on public.attempts to authenticated;
grant update (flagged, corrected_transcript, reviewed_by, reviewed_at) on public.attempts to authenticated;

revoke insert, update, delete on public.learners from authenticated, anon;
grant select on public.learners to authenticated;
grant update (consent_level, consent_recorded_at, consent_recorded_by, support_notes, active)
  on public.learners to authenticated;

revoke insert, update, delete on public.adapters, public.question_answers from authenticated, anon;

-- =============================================================================
-- Triggers
-- =============================================================================
-- Consent changes must record who and when; withdrawal removes audio references.
create or replace function app.on_consent_change() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.consent_level is distinct from old.consent_level then
    new.consent_recorded_at := now();
    new.consent_recorded_by := auth.uid();
    if new.consent_level <> 'app_and_training' then
      update public.attempts set audio_path = null where learner_id = new.id and audio_path is not null;
    end if;
  end if;
  return new;
end $$;
create trigger learners_consent_change before update on public.learners
  for each row execute function app.on_consent_change();

-- Teachers' review stamps are set by the server, not the client.
create or replace function app.on_attempt_review() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.corrected_transcript is distinct from old.corrected_transcript
     or new.flagged is distinct from old.flagged then
    new.reviewed_by := auth.uid();
    new.reviewed_at := now();
  end if;
  return new;
end $$;
create trigger attempts_review before update on public.attempts
  for each row execute function app.on_attempt_review();

-- =============================================================================
-- RPCs
-- =============================================================================
-- The only way a learner records an answer. Grades server-side and returns
-- feedback, so answers never reach the device before the learner commits.
create or replace function public.submit_attempt(
  p_question_id       uuid,
  p_input_method      public.input_method,
  p_confirmed_text    text,
  p_matched_option    text default null,
  p_raw_transcript    text default null,
  p_asr_confidence    real default null,
  p_recognition_tries smallint default 1,
  p_adapter_id        uuid default null,
  p_latency_ms        int default null,
  p_client_created_at timestamptz default null,
  p_attempt_id        uuid default null       -- client-generated for idempotent offline sync
) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_learner  public.learners%rowtype;
  v_question public.questions%rowtype;
  v_answer   public.question_answers%rowtype;
  v_correct  boolean;
  v_id       uuid := coalesce(p_attempt_id, gen_random_uuid());
  v_norm     text := app.normalize_answer(p_confirmed_text);
begin
  select * into v_learner from public.learners where id = auth.uid() and active;
  if not found then
    raise exception 'not an active learner' using errcode = '42501';
  end if;

  select * into v_question from public.questions where id = p_question_id and active;
  if not found or not app.learner_can_see_topic(v_question.topic_id) then
    raise exception 'question not available' using errcode = '42501';
  end if;

  -- Idempotency: replaying the same offline attempt returns the stored result.
  if exists (select 1 from public.attempts where id = v_id) then
    select * into v_answer from public.question_answers where question_id = p_question_id;
    return (select jsonb_build_object(
              'attempt_id', a.id, 'is_correct', a.is_correct,
              'correct_answer', v_answer.answer_text, 'explanation', v_answer.explanation,
              'duplicate', true)
            from public.attempts a where a.id = v_id and a.learner_id = auth.uid());
  end if;

  select * into v_answer from public.question_answers where question_id = p_question_id;
  if not found then
    raise exception 'question has no answer key' using errcode = 'P0002';
  end if;

  if v_question.answer_type = 'mcq' then
    v_correct := upper(coalesce(p_matched_option, '')) = upper(coalesce(v_answer.answer_key, ''));
  else
    v_correct := v_norm = app.normalize_answer(v_answer.answer_text)
              or v_norm = any (select app.normalize_answer(x) from unnest(v_answer.accepted_answers) x);
  end if;

  insert into public.attempts (
    id, learner_id, question_id, input_method, recognition_tries, raw_transcript,
    confirmed_text, matched_option, asr_confidence, adapter_id, is_correct,
    latency_ms, client_created_at)
  values (
    v_id, v_learner.id, p_question_id, p_input_method, p_recognition_tries,
    case when p_input_method = 'voice' then p_raw_transcript end,
    p_confirmed_text, upper(p_matched_option), p_asr_confidence, p_adapter_id,
    v_correct, p_latency_ms, p_client_created_at);

  return jsonb_build_object(
    'attempt_id', v_id,
    'is_correct', v_correct,
    'correct_answer', v_answer.answer_text,
    'explanation', v_answer.explanation,
    'upload_audio', v_learner.consent_level = 'app_and_training'
                    and p_input_method = 'voice',
    'audio_path', case when v_learner.consent_level = 'app_and_training' and p_input_method = 'voice'
                       then v_learner.id::text || '/' || v_id::text || '.wav' end,
    'duplicate', false);
end $$;
revoke all on function public.submit_attempt from public, anon;
grant execute on function public.submit_attempt to authenticated;

-- Called by the app after uploading audio for an attempt.
create or replace function public.attach_attempt_audio(p_attempt_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  update public.attempts a
     set audio_path = a.learner_id::text || '/' || a.id::text || '.wav'
   where a.id = p_attempt_id
     and a.learner_id = auth.uid()
     and a.input_method = 'voice'
     and exists (select 1 from public.learners l
                 where l.id = a.learner_id and l.consent_level = 'app_and_training');
  if not found then
    raise exception 'audio not allowed for this attempt' using errcode = '42501';
  end if;
end $$;
revoke all on function public.attach_attempt_audio from public, anon;
grant execute on function public.attach_attempt_audio to authenticated;

-- Promotion is atomic: retire the old active adapter, activate the new one.
-- Service role only (called by the training pipeline).
create or replace function public.promote_adapter(p_adapter_id uuid, p_reason text) returns void
language plpgsql security definer set search_path = public as $$
declare v_learner uuid;
begin
  select learner_id into v_learner from public.adapters where id = p_adapter_id and status = 'candidate'
    for update;
  if not found then raise exception 'adapter is not a candidate'; end if;
  update public.adapters set status = 'retired' where learner_id = v_learner and status = 'active';
  update public.adapters set status = 'active', promoted_at = now(), decision_reason = p_reason
   where id = p_adapter_id;
end $$;
revoke all on function public.promote_adapter from public, anon, authenticated;
grant execute on function public.promote_adapter to service_role;

-- =============================================================================
-- Reporting views (security_invoker: RLS of the caller applies)
-- =============================================================================
create view public.learner_progress with (security_invoker = true) as
select
  l.id                                   as learner_id,
  l.learner_code,
  l.class_id,
  l.consent_level,
  count(a.id)                            as attempts,
  count(a.id) filter (where a.input_method = 'voice')                              as voice_attempts,
  round(avg(case when a.input_method = 'voice' then (a.recognition_tries = 1)::int end)::numeric, 3)
                                         as first_try_rate,
  round(avg(a.is_correct::int)::numeric, 3)                                         as accuracy,
  round(avg(case when a.input_method = 'tap' then 1 else 0 end)::numeric, 3)        as tap_fallback_rate,
  count(a.id) filter (where a.flagged)   as flagged,
  max(a.created_at)                      as last_active,
  (select ad.version       from public.adapters ad where ad.learner_id = l.id and ad.status = 'active') as adapter_version,
  (select ad.wer_baseline  from public.adapters ad where ad.learner_id = l.id and ad.status = 'active') as wer_baseline,
  (select ad.wer_candidate from public.adapters ad where ad.learner_id = l.id and ad.status = 'active') as wer_current
from public.learners l
left join public.attempts a on a.learner_id = l.id
group by l.id;

-- Clips eligible for training: confirmed voice answers, consented, with audio.
-- Teacher corrections take priority over the learner's confirmation.
create view public.training_clips with (security_invoker = true) as
select
  a.id as attempt_id,
  a.learner_id,
  a.audio_path,
  coalesce(nullif(a.corrected_transcript, ''), a.confirmed_text) as label,
  a.created_at
from public.attempts a
join public.learners l on l.id = a.learner_id
where a.input_method = 'voice'
  and a.audio_path is not null
  and l.consent_level = 'app_and_training'
  and coalesce(nullif(a.corrected_transcript, ''), a.confirmed_text) is not null;
revoke all on public.training_clips from authenticated, anon;
grant select on public.training_clips to service_role;

grant select on public.learner_progress to authenticated;

-- =============================================================================
-- Storage buckets & policies
-- =============================================================================
insert into storage.buckets (id, name, public)
values ('recordings', 'recordings', false), ('adapters', 'adapters', false)
on conflict (id) do nothing;

-- recordings/<learner_id>/<attempt_id>.wav
create policy recordings_learner_upload on storage.objects for insert to authenticated
  with check (
    bucket_id = 'recordings'
    and (storage.foldername(name))[1] = auth.uid()::text
    and exists (select 1 from public.learners l
                where l.id = auth.uid() and l.consent_level = 'app_and_training')
  );
create policy recordings_teacher_read on storage.objects for select to authenticated
  using (
    bucket_id = 'recordings'
    and app.teaches_learner_path((storage.foldername(name))[1])
  );
-- adapters bucket: service role only (no policies for authenticated).
