# Phase 5: the Ghana recordings. In simple words

**Status: the loader is ready and tested with artificial beeps. No real person has been recorded, and there are no
results. Do not record anyone until the university has given ethics approval.**

## What the loader does

It reads recordings from a private folder on your own computer, checks them, and splits the phrases into training,
validation and test. It does not use the internet and does not train anything.

It **stops** if:

- `ethics.yaml` does not show an approval, or someone agreed before the approval date;
- a person is not a confirmed adult, or has not agreed to recording, storage **and** research use;
- a recording belongs to someone who is not in `participants.csv`, or who has withdrawn;
- the folder is inside a git repository, looks like Dropbox, Google Drive, OneDrive or iCloud, or the program runs on
  Kaggle or Colab.

It can only check what you write in the files. It cannot know whether someone really agreed, whether the computer
makes its own online backup, or whether a file has the wrong person's voice in it.

## Who and what (from the PT11 document)

- 3 to 5 adults (18 or over) with cerebral palsy, codes `GD01`, `GD02`, ...
- 2 or 3 speakers without an impairment who read the same phrases, codes `GC01`, `GC02`, ... They help separate the
  effect of accent from the effect of dysarthria.
- 150 to 200 short English phrases over several sessions: everyday needs, Ghanaian names and places.

## The private folder

    python -m pt11.ghana new ~/pt11_private

This makes a folder that only your user account can open:

    pt11_private/
      ethics.yaml          the committee, reference number and date
      participants.csv     one row per person, codes only
      phrases.csv          one row per phrase
      recordings/GD01/GD01_S1_P001_T1.wav

**File names:** `GD01_S2_P014_T1.wav` = person GD01, session 2, phrase P014, take 1. If a take goes wrong, record it
again as `T2`. The highest take is used. Never choose a take by how well a speech recogniser understood it.

**participants.csv:** answer `yes` or `no` in each consent column. For `GD` codes write group `dysarthria` and
diagnosis `cerebral palsy`; for `GC` codes write `comparison` and `none`. The diagnosis must come from the
participant or their therapist. Never guess it from how someone sounds.

**Names stay out.** Keep the list that links names to codes, and the signed consent forms, somewhere else: on paper in a
locked place, or in a separate encrypted file. The loader refuses extra columns such as `name`.

## Recording

- WAV or FLAC, at least 16,000 Hz (44,100 or 48,000 is fine; the loader converts it). Not MP3 or voice messages.
- A quiet room, the same phone and the same distance each time. One phrase per file.
- Allow breaks and stop whenever the person wants to. Several short sessions are better than one long one.
- If the person says something different from the phrase, record it again. The text must match what was said.
- Do not say names, ages or addresses of real people in a recording.

## Consent and withdrawal

- Explain the study in plain language, and read it aloud where needed. A speech difficulty is not an inability to
  consent. A participant may bring someone they trust, but the decision is theirs.
- Recording, storage and research use are three separate questions. Playing recordings to listeners (RQ6) is a fourth;
  answering `no` to it does not stop someone from taking part in the rest.
- If someone withdraws, write `yes` under `withdrawn`. The loader then refuses to run until you have deleted that
  person's recordings. Also delete backups, saved splits, and any model trained on their voice. The consent form must say
  from which point finished results can no longer be changed.
- Encrypt the disk or folder, and follow Ghana's Data Protection Act, 2012 (Act 843). Ask your supervisor how long to
  keep the recordings.

## Commands

    python -m pt11.ghana demo                    # try it now, with beeps
    python -m pt11.ghana check ~/pt11_private    # check everything; changes nothing
    python -m pt11.ghana split ~/pt11_private    # save the split, once, when all recording is finished

The split is saved inside the private folder, never in this repository. It is never changed afterwards.

**Fair testing:** a phrase that TORGO also has, or nearly has, is used only for training. The shared dysarthric model
(system B) may already have learned it from TORGO, so testing on it would look better than it should.

## Still to decide with your supervisor

1. **Where will the Ghana models be trained?** The recordings must not go to a public service, and this loader refuses
   Kaggle and Colab. Whisper small needs a GPU to train in reasonable time, so ask about a university computer.
2. Which ethics committee and which form apply?
3. Is a study of 3 to 5 speakers enough alongside TORGO? With so few people, results describe *these speakers*, not
   everyone in Ghana with cerebral palsy.

Running systems A to D on these recordings is not written yet. It depends on answer 1.
