-- =============================================================================
-- EduAccess seed content: Basic 5 Computing — "Input and Output Devices"
-- 30 questions across answer levels 1–3 (mcq, one word, short phrase).
-- Safe to re-run: content is keyed on (topic, prompt).
-- =============================================================================
do $$
declare
  v_topic uuid;
begin
  insert into public.topics (subject, level, name, keywords)
  values ('Computing', 'B5', 'Input and Output Devices', array[
    'keyboard','mouse','monitor','printer','speaker','speakers','microphone','scanner',
    'webcam','joystick','projector','headphones','touchscreen','input','output','device',
    'hardware','computer','screen','camera','storage','processor','barcode reader'])
  on conflict (subject, level, name) do update set keywords = excluded.keywords
  returning id into v_topic;

  create temporary table seed_q (
    pos int, kind public.answer_type, prompt text, options jsonb,
    akey text, answer text, accepted text[], explanation text
  ) on commit drop;

  insert into seed_q values
  -- Level 1: multiple choice --------------------------------------------------
  (1,'mcq','Which of these is an input device?',
     '[{"key":"A","text":"Monitor"},{"key":"B","text":"Keyboard"},{"key":"C","text":"Printer"},{"key":"D","text":"Speaker"}]',
     'B','Keyboard','{}','A keyboard sends letters and numbers into the computer, so it is an input device.'),
  (2,'mcq','Which device shows pictures and text from the computer?',
     '[{"key":"A","text":"Mouse"},{"key":"B","text":"Scanner"},{"key":"C","text":"Monitor"},{"key":"D","text":"Microphone"}]',
     'C','Monitor','{}','The monitor displays output from the computer.'),
  (3,'mcq','Which device prints work on paper?',
     '[{"key":"A","text":"Printer"},{"key":"B","text":"Webcam"},{"key":"C","text":"Keyboard"},{"key":"D","text":"Joystick"}]',
     'A','Printer','{}','A printer produces a paper copy, called hard copy.'),
  (4,'mcq','Which device do we use to point and click?',
     '[{"key":"A","text":"Speaker"},{"key":"B","text":"Mouse"},{"key":"C","text":"Monitor"},{"key":"D","text":"Projector"}]',
     'B','Mouse','{}','The mouse moves the pointer on the screen.'),
  (5,'mcq','Which device lets the computer hear your voice?',
     '[{"key":"A","text":"Microphone"},{"key":"B","text":"Printer"},{"key":"C","text":"Monitor"}]',
     'A','Microphone','{}','A microphone is an input device that captures sound.'),
  (6,'mcq','Which device lets you hear sound from the computer?',
     '[{"key":"A","text":"Scanner"},{"key":"B","text":"Keyboard"},{"key":"C","text":"Speaker"}]',
     'C','Speaker','{"speakers"}','Speakers are output devices for sound.'),
  (7,'mcq','A scanner is an ____ device.',
     '[{"key":"A","text":"Input"},{"key":"B","text":"Output"}]',
     'A','Input','{}','A scanner copies a paper document into the computer, so it is input.'),
  (8,'mcq','A projector is an ____ device.',
     '[{"key":"A","text":"Input"},{"key":"B","text":"Output"}]',
     'B','Output','{}','A projector shows the computer screen on a wall, so it is output.'),
  (9,'mcq','Which device takes live pictures and video into the computer?',
     '[{"key":"A","text":"Webcam"},{"key":"B","text":"Speaker"},{"key":"C","text":"Printer"},{"key":"D","text":"Monitor"}]',
     'A','Webcam','{"web cam"}','A webcam is an input device that captures video.'),
  (10,'mcq','Which device is mostly used to play computer games?',
     '[{"key":"A","text":"Printer"},{"key":"B","text":"Joystick"},{"key":"C","text":"Scanner"}]',
     'B','Joystick','{}','A joystick controls movement in games. It is an input device.'),
  (11,'mcq','Which of these is an output device?',
     '[{"key":"A","text":"Mouse"},{"key":"B","text":"Microphone"},{"key":"C","text":"Keyboard"},{"key":"D","text":"Printer"}]',
     'D','Printer','{}','A printer gives information out of the computer.'),
  (12,'mcq','Headphones are ____ devices.',
     '[{"key":"A","text":"Input"},{"key":"B","text":"Output"}]',
     'B','Output','{}','Headphones bring sound out of the computer.'),
  (13,'mcq','A touchscreen can be used for ____.',
     '[{"key":"A","text":"Input only"},{"key":"B","text":"Output only"},{"key":"C","text":"Both input and output"}]',
     'C','Both input and output','{}','A touchscreen shows output and also accepts your touch as input.'),
  (14,'mcq','The physical parts of a computer we can touch are called ____.',
     '[{"key":"A","text":"Software"},{"key":"B","text":"Hardware"}]',
     'B','Hardware','{}','Hardware is the parts you can touch; software is the programs.'),
  (15,'mcq','A barcode reader at the shop is an ____ device.',
     '[{"key":"A","text":"Input"},{"key":"B","text":"Output"}]',
     'A','Input','{}','It reads the barcode into the computer, so it is input.'),
  -- Level 2: one word ---------------------------------------------------------
  (16,'word','Name the device we use to type letters.',null,null,'keyboard','{}','We type with a keyboard.'),
  (17,'word','Name the device that moves the pointer on the screen.',null,null,'mouse','{}','The mouse moves the pointer.'),
  (18,'word','Name the screen that shows the computer''s output.',null,null,'monitor','{"screen"}','The monitor shows output.'),
  (19,'word','Name the device that puts your work on paper.',null,null,'printer','{}','A printer makes hard copy.'),
  (20,'word','Name the device that records your voice.',null,null,'microphone','{"mic"}','A microphone records sound.'),
  (21,'word','Name the device that plays sound out loud.',null,null,'speaker','{"speakers"}','Speakers play sound.'),
  (22,'word','Name the device that copies a paper picture into the computer.',null,null,'scanner','{}','A scanner copies paper into the computer.'),
  (23,'word','Name the camera on top of a laptop screen.',null,null,'webcam','{"web cam","camera"}','That is a webcam.'),
  (24,'word','Is a keyboard input or output?',null,null,'input','{}','A keyboard is an input device.'),
  (25,'word','Is a monitor input or output?',null,null,'output','{}','A monitor is an output device.'),
  -- Level 3: short phrase -----------------------------------------------------
  (26,'phrase','What do we call a device that sends data into the computer?',null,null,'input device','{"an input device"}','A device that sends data in is an input device.'),
  (27,'phrase','What do we call a device that gives information out of the computer?',null,null,'output device','{"an output device"}','A device that gives information out is an output device.'),
  (28,'phrase','Name two input devices.',null,null,'keyboard and mouse',
     '{"mouse and keyboard","keyboard and microphone","mouse and microphone","keyboard and scanner","mouse and scanner"}',
     'Examples are keyboard, mouse, microphone and scanner.'),
  (29,'phrase','Name two output devices.',null,null,'monitor and printer',
     '{"printer and monitor","monitor and speaker","printer and speaker","monitor and speakers","printer and speakers"}',
     'Examples are monitor, printer, speaker and projector.'),
  (30,'phrase','What does a printer produce?',null,null,'hard copy','{"a hard copy","paper copy","printed paper"}','A printer produces hard copy.');

  insert into public.questions (topic_id, answer_type, prompt, options, position)
  select v_topic, s.kind, s.prompt, s.options, s.pos
  from seed_q s
  where not exists (select 1 from public.questions q where q.topic_id = v_topic and q.prompt = s.prompt);

  insert into public.question_answers (question_id, answer_key, answer_text, accepted_answers, explanation)
  select q.id, s.akey, s.answer, s.accepted, s.explanation
  from seed_q s join public.questions q on q.topic_id = v_topic and q.prompt = s.prompt
  on conflict (question_id) do update
    set answer_key = excluded.answer_key, answer_text = excluded.answer_text,
        accepted_answers = excluded.accepted_answers, explanation = excluded.explanation;
end $$;
