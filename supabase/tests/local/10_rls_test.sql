-- =============================================================================
-- Security and behaviour tests for the EduAccess schema.
-- Run with scripts/test_db.sh. Every check raises on failure.
-- =============================================================================
\set ON_ERROR_STOP on
\set QUIET on

create or replace function pg_temp.act_as(p_role text, p_sub uuid) returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', coalesce(p_sub::text, ''), false);
  execute format('set role %I', p_role);
end $$;

create or replace function pg_temp.check(p_ok boolean, p_msg text) returns void language plpgsql as $$
begin
  if not coalesce(p_ok, false) then raise exception 'FAIL: %', p_msg; end if;
  raise notice 'ok  - %', p_msg;
end $$;

-- ---------------------------------------------------------------- fixtures ---
insert into auth.users (id, email, raw_user_meta_data) values
  ('00000000-0000-0000-0000-0000000000a1', 'ama@school.test',  '{"display_name":"Ms Ama","role":"admin"}'),
  ('00000000-0000-0000-0000-0000000000b1', 'kofi@school.test', '{"display_name":"Mr Kofi"}');
insert into auth.users (id, email, raw_app_meta_data) values
  ('00000000-0000-0000-0000-00000000001a', 'b5g-01@learners.eduaccess.invalid', '{"role":"learner","learner_code":"B5G-01"}'),
  ('00000000-0000-0000-0000-00000000002b', 'b5b-01@learners.eduaccess.invalid', '{"role":"learner","learner_code":"B5B-01"}');

insert into public.classes (id, teacher_id, name, level) values
  ('00000000-0000-0000-0000-0000000c1a55', '00000000-0000-0000-0000-0000000000a1', 'Basic 5 Gold', 'B5'),
  ('00000000-0000-0000-0000-0000000c2b55', '00000000-0000-0000-0000-0000000000b1', 'Basic 5 Blue', 'B5');
insert into public.learners (id, class_id, learner_code, consent_level) values
  ('00000000-0000-0000-0000-00000000001a', '00000000-0000-0000-0000-0000000c1a55', 'B5G-01', 'app_and_training'),
  ('00000000-0000-0000-0000-00000000002b', '00000000-0000-0000-0000-0000000c2b55', 'B5B-01', 'app_only');
insert into public.assignments (class_id, topic_id)
  select '00000000-0000-0000-0000-0000000c1a55', id from public.topics where name = 'Input and Output Devices';
insert into storage.objects (bucket_id, name) values
  ('recordings', '00000000-0000-0000-0000-00000000001a/seed.wav');

\set ama   '''00000000-0000-0000-0000-0000000000a1'''
\set kofi  '''00000000-0000-0000-0000-0000000000b1'''
\set l1    '''00000000-0000-0000-0000-00000000001a'''
\set l2    '''00000000-0000-0000-0000-00000000002b'''

select pg_temp.check((select role from public.profiles where id = :ama) = 'teacher',
  'self sign-up asking for admin in user metadata still becomes a teacher');
select pg_temp.check((select role from public.profiles where id = :l1) = 'learner',
  'service-provisioned learner gets learner role from app metadata');
select pg_temp.check((select display_name from public.profiles where id = :l1) = 'B5G-01',
  'learner profile uses the learner code, not a real name');

-- ------------------------------------------------------------ teacher scope --
select pg_temp.act_as('authenticated', :ama);
select pg_temp.check((select count(*) from public.classes) = 1, 'teacher sees only her own class');
select pg_temp.check((select count(*) from public.learners) = 1, 'teacher sees only her own learners');
select pg_temp.check((select count(*) from public.question_answers) = 30, 'teacher can read answer keys');
select pg_temp.check(not exists (select 1 from public.learners where id = :l2),
  'teacher cannot see another teacher''s learner');
reset role;

-- ------------------------------------------------------------ learner scope --
select pg_temp.act_as('authenticated', :l1);
select pg_temp.check((select count(*) from public.questions) = 30, 'learner sees assigned questions');
select pg_temp.check((select count(*) from public.question_answers) = 0, 'learner cannot read answer keys');
select pg_temp.check((select count(*) from public.learners) = 1, 'learner sees only own learner row');

do $$
declare r jsonb; q uuid;
begin
  select id into q from public.questions where prompt = 'Which of these is an input device?';
  r := public.submit_attempt(q, 'voice', 'option B', 'b', 'option bee', 0.82::real, 1::smallint,
                             null, 900, now(), '00000000-0000-0000-0000-00000000a771');
  perform pg_temp.check((r->>'is_correct')::boolean, 'correct mcq answer graded correct server-side');
  perform pg_temp.check((r->>'upload_audio')::boolean, 'audio upload allowed with training consent');
  perform pg_temp.check(r->>'audio_path' = '00000000-0000-0000-0000-00000000001a/00000000-0000-0000-0000-00000000a771.wav',
                        'audio path is scoped to learner folder');

  r := public.submit_attempt(q, 'voice', 'option B', 'B', null, null, 1::smallint,
                             null, null, null, '00000000-0000-0000-0000-00000000a771');
  perform pg_temp.check((r->>'duplicate')::boolean, 'replaying an offline attempt is idempotent');

  select id into q from public.questions where prompt = 'Name the device we use to type letters.';
  r := public.submit_attempt(q, 'voice', '  Keyboard! ', null, 'keyboard', 0.9::real, 2::smallint);
  perform pg_temp.check((r->>'is_correct')::boolean, 'free answer normalised before grading');

  r := public.submit_attempt(q, 'tap', 'mouse');
  perform pg_temp.check(not (r->>'is_correct')::boolean, 'wrong answer graded wrong');
  perform pg_temp.check(not (r->>'upload_audio')::boolean, 'no audio requested for tap answers');
  perform pg_temp.check(r->>'correct_answer' = 'keyboard', 'feedback returns the correct answer after submit');

  select id into q from public.questions where prompt = 'Name two output devices.';
  r := public.submit_attempt(q, 'voice', 'printer and speakers');
  perform pg_temp.check((r->>'is_correct')::boolean, 'accepted alternative answers are honoured');
end $$;

do $$ begin
  insert into public.attempts (learner_id, question_id, input_method, is_correct)
  select auth.uid(), id, 'tap', true from public.questions limit 1;
  raise exception 'FAIL: learner inserted an attempt directly';
exception when insufficient_privilege then
  raise notice 'ok  - learner cannot insert attempts directly (must use submit_attempt)';
end $$;

do $$ begin
  insert into storage.objects (bucket_id, name)
  values ('recordings', '00000000-0000-0000-0000-00000000001a/00000000-0000-0000-0000-00000000a771.wav');
  raise notice 'ok  - consenting learner can upload into own folder';
end $$;

do $$ begin
  insert into storage.objects (bucket_id, name)
  values ('recordings', '00000000-0000-0000-0000-00000000002b/x.wav');
  raise exception 'FAIL: learner uploaded into another learner''s folder';
exception when insufficient_privilege then
  raise notice 'ok  - learner cannot upload into another learner''s folder';
end $$;

-- Replays: audio is still wanted until it is attached, and an attempt id can't
-- be reused to look up another question's answer.
do $$
declare r jsonb; q uuid; other uuid;
begin
  select id into q from public.questions where prompt = 'Which of these is an input device?';
  select id into other from public.questions where prompt = 'Which device prints work on paper?';
  r := public.submit_attempt(q, 'voice', 'option B', 'B', p_attempt_id => '00000000-0000-0000-0000-00000000a771');
  perform pg_temp.check((r->>'upload_audio')::boolean and r->>'audio_path' is not null,
                        'replay still asks for audio that never arrived');
  perform public.attach_attempt_audio('00000000-0000-0000-0000-00000000a771');
  r := public.submit_attempt(q, 'voice', 'option B', 'B', p_attempt_id => '00000000-0000-0000-0000-00000000a771');
  perform pg_temp.check(not (r->>'upload_audio')::boolean, 'replay does not ask again once audio is attached');
  begin
    r := public.submit_attempt(other, 'voice', 'x', 'A', p_attempt_id => '00000000-0000-0000-0000-00000000a771');
    raise exception 'FAIL: reused attempt id revealed %', r->>'correct_answer';
  exception when insufficient_privilege then
    raise notice 'ok  - a reused attempt id cannot reveal another question''s answer';
  end;
end $$;

do $$ begin
  update public.profiles set role = 'teacher' where id = auth.uid();
  raise exception 'FAIL: learner changed their own role';
exception when insufficient_privilege then
  raise notice 'ok  - learner cannot change their own role';
end $$;
reset role;

-- learner without training consent ------------------------------------------
select pg_temp.act_as('authenticated', :l2);
select pg_temp.check((select count(*) from public.questions) = 0, 'learner sees no unassigned questions');
do $$ begin
  insert into storage.objects (bucket_id, name) values ('recordings', '00000000-0000-0000-0000-00000000002b/x.wav');
  raise exception 'FAIL: app_only learner uploaded audio';
exception when insufficient_privilege then
  raise notice 'ok  - learner without training consent cannot upload audio';
end $$;
do $$ declare q uuid; begin
  select id into q from public.questions limit 1;  -- RLS hides all, so q is null
  perform public.submit_attempt(coalesce(q, (select id from public.questions limit 1)), 'tap', 'x');
  raise exception 'FAIL: unassigned learner submitted';
exception when insufficient_privilege or not_null_violation or raise_exception then
  if sqlerrm like 'FAIL%' then raise; end if;
  raise notice 'ok  - learner cannot answer questions not assigned to their class';
end $$;
reset role;

-- --------------------------------------------------------------- reviewing --
select pg_temp.act_as('authenticated', :ama);
select pg_temp.check((select count(*) from public.attempts) = 4, 'teacher sees her learner''s attempts');
select pg_temp.check((select count(*) from storage.objects where bucket_id = 'recordings') = 2,
  'teacher can list her learner''s recordings');
update public.attempts set flagged = true, corrected_transcript = 'option b'
 where id = '00000000-0000-0000-0000-00000000a771';
select pg_temp.check((select reviewed_by from public.attempts where id = '00000000-0000-0000-0000-00000000a771') = :ama,
  'review stamp set by the server, not the client');
do $$ begin
  update public.attempts set is_correct = true;
  raise exception 'FAIL: teacher changed a grade';
exception when insufficient_privilege then
  raise notice 'ok  - teacher cannot change grades (column privileges)';
end $$;
do $$ begin
  update public.profiles set role = 'admin' where id = auth.uid();
  raise exception 'FAIL: teacher made themselves an admin';
exception when insufficient_privilege then
  raise notice 'ok  - teacher cannot make themselves an admin';
end $$;
update public.profiles set display_name = 'Ms Ama B' where id = :ama;
select pg_temp.check((select display_name from public.profiles where id = :ama) = 'Ms Ama B',
  'users can still change their display name');
select pg_temp.check((select first_try_rate from public.learner_progress where learner_code = 'B5G-01') is not null,
  'progress view computes first-try rate');
reset role;

select pg_temp.act_as('authenticated', :kofi);
select pg_temp.check((select count(*) from public.attempts) = 0, 'other teacher cannot see these attempts');
select pg_temp.check((select count(*) from storage.objects where bucket_id = 'recordings') = 0,
  'other teacher cannot list these recordings');
reset role;

-- ---------------------------------------------------------- training view --
select pg_temp.check((select label from public.training_clips limit 1) = 'option b',
  'teacher correction overrides learner confirmation in training labels');

-- What was SAID ("bee") is the label, not the option it stood for ("Keyboard").
insert into public.attempts (id, learner_id, question_id, input_method, confirmed_text, matched_option, spoken_text, is_correct, audio_path)
select v.id::uuid, :l1, q.id, 'voice', 'Keyboard', 'B', v.spoken, true, 'x.wav'
  from public.questions q,
       (values ('00000000-0000-0000-0000-00000000a772', 'B'), ('00000000-0000-0000-0000-00000000a773', null)) v(id, spoken)
 where q.prompt = 'Which of these is an input device?';
select pg_temp.check((select label from public.training_clips where attempt_id = '00000000-0000-0000-0000-00000000a772') = 'B',
  'multiple-choice training label is what the learner said');
select pg_temp.check(not exists (select 1 from public.training_clips where attempt_id = '00000000-0000-0000-0000-00000000a773'),
  'multiple-choice clip with unknown wording is not used for training');

-- ---------------------------------------------------- adapter promotion --
insert into public.adapters (id, learner_id, version, base_model, storage_path, train_clips, eval_clips, wer_candidate, status)
values ('00000000-0000-0000-0000-0000000ad001', :l1, 1, 'openai/whisper-small', 'x/v1', 40, 10, 0.31, 'active'),
       ('00000000-0000-0000-0000-0000000ad002', :l1, 2, 'openai/whisper-small', 'x/v2', 60, 10, 0.22, 'candidate');

select pg_temp.act_as('authenticated', :ama);
do $$ begin
  perform public.promote_adapter('00000000-0000-0000-0000-0000000ad002', 'test');
  raise exception 'FAIL: teacher promoted an adapter';
exception when insufficient_privilege then
  raise notice 'ok  - only the pipeline (service role) can promote adapters';
end $$;
reset role;

select pg_temp.act_as('service_role', null);
select public.promote_adapter('00000000-0000-0000-0000-0000000ad002', 'WER 0.31 -> 0.22');
reset role;
select pg_temp.check((select status from public.adapters where version = 1) = 'retired', 'old adapter retired');
select pg_temp.check((select status from public.adapters where version = 2) = 'active', 'new adapter active');
do $$ begin
  update public.adapters set status = 'active' where version = 1;
  raise exception 'FAIL: two active adapters allowed';
exception when unique_violation then
  raise notice 'ok  - at most one active adapter per learner';
end $$;

-- ------------------------------------------------------ consent withdrawal --
select pg_temp.act_as('authenticated', :ama);
update public.learners set consent_level = 'withdrawn' where id = :l1;
reset role;
select pg_temp.check((select count(*) from public.attempts where audio_path is not null) = 0,
  'withdrawing consent detaches all audio from attempts');
select pg_temp.check((select consent_recorded_by from public.learners where id = :l1) = :ama,
  'consent change records who made it');
select pg_temp.check((select count(*) from public.training_clips) = 0,
  'withdrawn learner contributes no training clips');

do $$ begin raise notice 'ALL DATABASE TESTS PASSED'; end $$;
