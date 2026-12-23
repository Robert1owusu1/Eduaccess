-- =============================================================================
-- Close loopholes found in review
--   1. Users could change their own role through the profiles update policy.
--   2. Multiple-choice training labels held the option text ("Keyboard") even
--      when the learner said the letter ("bee").
--   3. Replaying an attempt never asked again for audio that failed to upload,
--      and could return the answer to a different question.
-- =============================================================================

-- 1. Only the display name is user-editable. Roles are set by the server.
revoke insert, update, delete on public.profiles from authenticated, anon;
grant update (display_name) on public.profiles to authenticated;

-- 2. The words the learner actually said, when known. Null = unknown.
alter table public.attempts
  add column spoken_text text check (char_length(spoken_text) <= 300);

create or replace view public.training_clips with (security_invoker = true) as
select
  a.id as attempt_id,
  a.learner_id,
  a.audio_path,
  c.label,
  a.created_at
from public.attempts a
join public.learners l on l.id = a.learner_id
cross join lateral (
  select coalesce(
    nullif(a.corrected_transcript, ''),
    -- For multiple choice, confirmed_text is the option, not the words spoken,
    -- so clips with unknown wording wait for a teacher's correction.
    case when a.matched_option is null then a.confirmed_text else nullif(a.spoken_text, '') end
  ) as label
) c
where a.input_method = 'voice'
  and a.audio_path is not null
  and l.consent_level = 'app_and_training'
  and c.label is not null;

-- 3. submit_attempt gains p_spoken_text, so the old signature is dropped
--    (two overloads would be ambiguous for callers using named arguments).
drop function public.submit_attempt(
  uuid, public.input_method, text, text, text, real, smallint, uuid, int, timestamptz, uuid);

create function public.submit_attempt(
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
  p_attempt_id        uuid default null,      -- client-generated for idempotent offline sync
  p_spoken_text       text default null       -- words actually said; training label for mcq
) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_learner  public.learners%rowtype;
  v_question public.questions%rowtype;
  v_answer   public.question_answers%rowtype;
  v_attempt  public.attempts%rowtype;
  v_replay   boolean;
  v_upload   boolean;
  v_correct  boolean;
  v_id       uuid := coalesce(p_attempt_id, gen_random_uuid());
  v_norm     text := app.normalize_answer(p_confirmed_text);
begin
  select * into v_learner from public.learners where id = auth.uid() and active;
  if not found then
    raise exception 'not an active learner' using errcode = '42501';
  end if;

  -- Idempotency: replaying the same offline attempt returns the stored result.
  -- It must be this learner's attempt at this question, or it would reveal
  -- another question's answer.
  select * into v_attempt from public.attempts where id = v_id;
  v_replay := found;
  if v_replay and (v_attempt.learner_id <> v_learner.id or v_attempt.question_id <> p_question_id) then
    raise exception 'attempt id already used' using errcode = '42501';
  end if;

  if not v_replay then
    select * into v_question from public.questions where id = p_question_id and active;
    if not found or not app.learner_can_see_topic(v_question.topic_id) then
      raise exception 'question not available' using errcode = '42501';
    end if;
  end if;

  select * into v_answer from public.question_answers where question_id = p_question_id;
  if not found then
    raise exception 'question has no answer key' using errcode = 'P0002';
  end if;

  if not v_replay then
    if v_question.answer_type = 'mcq' then
      v_correct := upper(coalesce(p_matched_option, '')) = upper(coalesce(v_answer.answer_key, ''));
    else
      v_correct := v_norm = app.normalize_answer(v_answer.answer_text)
                or v_norm = any (select app.normalize_answer(x) from unnest(v_answer.accepted_answers) x);
    end if;

    insert into public.attempts (
      id, learner_id, question_id, input_method, recognition_tries, raw_transcript,
      confirmed_text, matched_option, spoken_text, asr_confidence, adapter_id, is_correct,
      latency_ms, client_created_at)
    values (
      v_id, v_learner.id, p_question_id, p_input_method, p_recognition_tries,
      case when p_input_method = 'voice' then p_raw_transcript end,
      p_confirmed_text, upper(p_matched_option),
      case when p_input_method = 'voice' then left(p_spoken_text, 300) end,
      p_asr_confidence, p_adapter_id, v_correct, p_latency_ms, p_client_created_at)
    returning * into v_attempt;
  end if;

  -- Also true on a replay whose audio never arrived.
  v_upload := v_learner.consent_level = 'app_and_training'
              and v_attempt.input_method = 'voice'
              and v_attempt.audio_path is null;

  return jsonb_build_object(
    'attempt_id', v_id,
    'is_correct', v_attempt.is_correct,
    'correct_answer', v_answer.answer_text,
    'explanation', v_answer.explanation,
    'upload_audio', v_upload,
    'audio_path', case when v_upload then v_learner.id::text || '/' || v_id::text || '.wav' end,
    'duplicate', v_replay);
end $$;
revoke all on function public.submit_attempt from public, anon;
grant execute on function public.submit_attempt to authenticated;
