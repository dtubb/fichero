# Audio and video sources — sources with a time line — Design Spec (#975, #3208, #4933)

> Milestone: read-any-hand
> Manual: TBD — the "Sources" section needs a page "Recordings": importing audio and video, transcribing a recording
> in a recipe, playing it with its transcript, and what a stretch of time can carry.

> **Status: DRAFT 2026-12-11, awaiting the owner's approval.** Proposed by the Fichero Server surface review of
> 2026-12-10 (its Spec coverage section, new spec 4): a whole kind of source has two working tools, two feature
> flags and no source view, and no spec named either tool. Written from the code at `344da60db1`.
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built ·
> **[BROKEN]** the code contradicts the rule.
>
> **Owns / Does not own.** This spec OWNS a recording as a source from the tool to the screen: what the tools
> `audio_transcribe` and `video_describe` do with one, the transcript they leave and its times, a recording in a
> recipe beside pages, the release state of the two tool groups (`workflowToolsAudio`, `workflowToolsVideo`), and the
> source view: the player, the transcript beside it, and what the Reader and the Inspector show for a recording. It
> does NOT own: which files import as audio or video, the sentence a recording with no text carries, and a subtitle
> file beside a recording (`importer/importer.md`, `importer.format-coverage-gaps`,
> `importer.timecoded-transcript-ingest`); a segment that is a stretch of time (`source/segments-and-geometry.md`,
> `source.segment.time-span`), on which this spec's timed lines stand; the Whisper and Apple Speech runtimes, their
> downloads and what stays loaded (`ai/local-runtimes.md`, `runtime.whisper.resident`,
> `runtime.apple.speech-or-none`); what a transcription sent to a provider costs (`ai/where-models-run.md`,
> `ai.where.remote-audio-priced`); the card every tool shows and the palette's gate
> (`source/recipe-tools.md`, `recipe-tools.card.release-state-is-applied`); the Whisper row in the Models window
> (`ui/models-and-compute-window.md`); a run's progress (`ui/activity-pane.md`); editing a reading
> (`source/editable-reader.md`).

## Intent (the design)

An interview, a lecture, a film of a ceremony: a recording is a source like a page is. A page has a surface and its
segments are areas; a recording has a time line and its segments are stretches of time. Everything a person does with
a page they do with a recording: a recipe step reads it (the reading is a transcript), the reading is searched,
corrected, marked and linked, and each line leads back to its place in the source. On a page the place is where the
ink is; in a recording it is when the words are said.

Today the middle of that exists and the two ends do not meet. A recording imports and plays, and a tool turns it into
text. But the text has no times, so a line cannot lead back to its moment, and the player and the text are never on
screen together.

## What exists today (read at `344da60db1`)

- **Import** (owned by `importer/importer.md`). Seven extensions import as audio (`.mp3`, `.wav`, `.m4a`, `.aac`,
  `.flac`, `.ogg`, `.wma`) and five as video (`.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`)
  (`fichero-server/src/fichero_server/importers/ingest.py`). A recording with no text carries a sentence saying so.
  A `.srt`, `.vtt` or `.sbv` file of the recording's name beside it becomes the recording's text and an artifact of
  kind `transcript` whose data is a list of timed lines (`start_ms`, `end_ms`, an optional `speaker`, `text`;
  `loaders/transcript_loader.py`).
- **Transcribe Audio** (`audio_transcribe`, group Audio; `workflows/tools/audio_transcribe.py`, `audio_base.py`).
  Takes audio files. Its setting `audio_mode` picks one of three ways: Whisper on this Mac (the default; sizes tiny
  to large-v3 and turbo, default base), Apple Speech, or a provider. It saves an artifact of kind `transcription`,
  makes it the recording's text and has it indexed for search. A file that fails leaves the others to finish and the
  step says how many failed. The Whisper call returns text only (`llm/whisper_runtime.py`, `transcribe_sync`): the
  times Whisper gives each stretch are dropped. The tool has a setting Include timestamps that no code reads.
- **Describe Video** (`video_describe`, group Video; `video_describe.py`, `video_base.py`). Takes video files.
  Samples frames (one a second, ten at most, by default), sends them together to a model that reads images, pulls
  the sound out and transcribes it with Whisper, and saves both under two headings as an artifact of kind
  `video_description` and as the video's text. It has no language setting: the sound is transcribed as English.
  Frames and sound are read in-process with the bundled PyAV.
- **In a recipe.** One shipped recipe, Transcribe Audio (`resources/default_workflows/transcribe_audio.json`):
  Files, then Transcribe Audio with Whisper base and the language detected. Set Up's job `transcribe-speech` uses it
  (`recipes/start.py`). Steps that take a page image leave recordings out and say how many
  (`recipes/runner.py`).
- **Release state.** `features.yaml`: `workflowToolsAudio` is alpha, `workflowToolsVideo` is dev. The palette reads
  neither.
- **In the app.** A recording opens in the source pane as the system player
  (`fichero/fichero/Views/Preview/MediaStreamPreview.swift`), fed through the generated client. The operation that
  serves a source's file takes no byte range, so the whole file is fetched before the first play. Formats the system
  cannot play (`.mkv`, `.avi`, `.webm`, `.ogg`, `.wma`, `.flac`) open through Quick Look after a full download. A
  recording that has text still opens as the player alone
  (`fichero/fichero/Views/Preview/EditorView.swift`). The Reader offers the kind `transcription` as a reading and
  not the kind `transcript`.

## What the person sees

Drafted from the surface review; apart from the player none of it is built. The main window shows the recording, its
segments and its readings; it has no Activity pane and no Models pane. A run's progress is read in the Activity
window, and the Whisper model is a row in the Models window.

- **Opener.** Selecting a recording in the library opens it in the source pane, as a page opens. Transcribing is a
  step: the tool Transcribe Audio in the Recipe Designer, or the recipe Transcribe Audio run from the run bar or the
  context menu on a selection of recordings.
- **Source pane.** The system player on top (for audio, its controls with a waveform; for video, the picture). Under
  it the transcript as a list of lines, each with its start time and, when known, its speaker. The line being spoken
  is highlighted and kept in view while the recording plays. Clicking a line plays from its start. Space plays and
  pauses; the arrow keys move a line at a time.
- **Reader.** A transcript is a reading, chosen in the Reader's readings menu beside a translation or a summary of
  it. In the Reader a line shows its start time in the margin; clicking the time plays from there.
- **Inspector.** For the recording: its length, format and size, and the reading's tool, model and language. For a
  selected line: its start and end, its speaker, and its marks and links, as for a segment of a page.
- **Selection and context menu.** A selection in the transcript is a stretch of time. Its context menu has what a
  selection on a page has (Highlight, Add Note, Link…, Copy) and Copy Link to This Moment.
- **Empty.** A recording with no transcript shows the player and, under it, the system's empty-content view: "No
  transcript", the sentence the importer gave, and a button Transcribe….
- **Loading.** The player's controls appear at once with the length unknown until the file answers; while a
  transcription runs, the transcript area says so with a link to the Activity window, and lines appear when the step
  ends.
- **Error.** A recording the system cannot play says which format it is and offers Open in Quick Look. A step that
  failed says why in the Activity window and leaves the recording's text as it was. A missing Whisper model names
  the model and opens the Models window.
- **Acceptance.** A person imports a voice memo, runs Transcribe Audio on it, opens it, clicks the fifth line and
  hears that line; searching the library for a word in it finds the recording and opens it at that line.

## Behaviours

### A. The transcribe tool

- `av.transcribe.a-recording-becomes-text` — **[PARTIAL]** (#4628) Transcribe Audio turns each audio file into text
  with Whisper on this Mac, Apple Speech or a provider, saves it as the recording's reading and its text, and has
  it indexed; one file that fails does not stop the others, and the step says how many failed. *Built:* the three
  ways and the saving; Whisper never loads into Fichero Server's process from an undeclared package, and a provider
  call goes through the call path every other model call takes. *Not built:* no test runs the tool on a recording and reads back the saved
  reading; Apple Speech does not run in the shipped app (`runtime.apple.speech-or-none`). Acceptance: the tool run
  on a short spoken clip leaves one reading of kind `transcription` holding the words said. *Tests:*
  `fichero-server/tests/unit/workflows/test_audio_base.py`, `fichero-server/tests/unit/llm/test_whisper_runtime.py`.
- `av.transcribe.the-transcript-is-timed` — **[BROKEN]** (#975) a transcript made by the tool keeps the time of each
  line, in the same shape an imported subtitle file gives (`start_ms`, `end_ms`, `speaker`, `text`). Today the
  shipped recipe says the transcript is saved timed, and the tool offers Include timestamps, but the Whisper call
  returns text alone and no code reads the setting. Acceptance: a clip of two sentences with a pause between them
  gives two lines whose times do not overlap and lie inside the clip's length; the setting is gone. *Test:* to
  write, test_a_whisper_transcript_keeps_its_times (`fichero-server/tests/unit/workflows/`).
- `av.transcribe.one-kind-of-transcript` — **[BROKEN]** (#975) a transcript is one kind of reading however it came.
  Today a subtitle file is saved as kind `transcript` and the tool's result as kind `transcription`, and the Reader
  offers only the second, so an imported timed transcript is not offered as a reading. Acceptance: a recording
  imported with an `.srt` beside it and a recording transcribed by the tool both show one reading of the same kind
  in the Reader's menu. *Test:* to write, test_an_imported_and_a_made_transcript_are_one_kind
  (`fichero-server/tests/unit/loaders/`).

### B. The video tool

- `av.video.described-and-transcribed` — **[PARTIAL]** (#4322) Describe Video samples frames of a video, has a model
  that reads images describe them, transcribes the sound, and saves the description and the transcript as the
  video's reading and text. *Built:* all of that, with the detail level and the focus in the instructions.
  *Not built:* the frames carry no time, so the description cannot say when a thing is seen; no test decodes a
  video. Acceptance: the tool run on a short clip with speech leaves a reading with a description and the words
  said. *Test:* `fichero-server/tests/unit/workflows/test_video_describe_tool.py`.
- `av.video.sound-in-its-language` — **[BROKEN]** (#4322) the sound of a video is transcribed in its language, set
  on the step or detected, as for an audio file. Today the tool has no language setting and calls Whisper with
  English. Acceptance: a clip spoken in Spanish with the language left to detect gives Spanish words. *Test:* to
  write, test_video_sound_uses_the_steps_language (`fichero-server/tests/unit/workflows/`).
- `av.video.a-failure-is-said-not-saved` — **[BROKEN]** (#4322) a video the tool could not read fails the step for
  that file and saves nothing. Today, when both the frames and the sound fail, the two failure messages are saved as
  the video's text and reading and the step reports no error; when the sound alone fails, the description is saved
  and nothing says the sound was lost. Acceptance: a file that is not a video leaves its text unchanged and the step
  reports the file and the reason; a video with no sound track says so in the step's result. *Test:* to write,
  test_a_failed_video_saves_nothing (`fichero-server/tests/unit/workflows/`).

### C. Lines in time

- `av.segments.a-timed-line-is-a-segment` — **[GAP]** (#4933) each timed line of a transcript, imported or made, is a
  segment of the recording whose shape is its stretch of time, with its speaker when known, so it can be marked,
  linked, noted and cited as a line of a page can. Today the timed lines live inside one artifact's data and nothing
  can point at one. Stands on `source.segment.time-span`. Acceptance: after transcription, the recording's segments
  number its lines, in time order, and a note can be linked to one. *Test:* to write,
  test_a_transcript_line_is_a_time_segment (`fichero-server/tests/unit/workflows/`).

### D. In a recipe

- `av.recipe.recordings-are-not-pages` — **[OK]** (#4322) in a library of pages and recordings, a step that takes a
  page image, or what is found on one, leaves the recordings out and says how many; a step that takes text takes a
  recording once it has some. *Test:* `fichero-server/tests/unit/recipes/test_recordings_are_not_pages.py`.
- `av.recipe.transcribe-audio-ships` — **[PARTIAL]** (#4628) one recipe, Transcribe Audio, ships: Files, then the
  tool with Whisper and the language detected; Set Up's job for speech uses it. *Built:* the recipe and the job's
  link to it. *Not built:* no test runs it; there is no shipped recipe for video. Acceptance: Start on a library
  holding one voice memo runs the recipe and the memo has a reading. *Test:* to write,
  test_start_transcribes_a_recording (`fichero-server/tests/unit/recipes/`).
- `av.recipe.release-state` — **[PARTIAL]** (#4322) the audio tools are alpha (`workflowToolsAudio`) and the video
  tools are dev (`workflowToolsVideo`) until this spec's source view is built, then both follow the app's release.
  *Built:* the two flags. *Not built:* nothing reads them, so both tools are offered on every build
  (`recipe-tools.card.release-state-is-applied` owns the gate). *Test:*
  `fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorPaletteGateTests.swift` (changed with that line).

### E. The source view

- `av.view.a-recording-plays-in-place` — **[PARTIAL]** (#3208) a recording plays in the source pane with the
  system's player, its bytes coming through the same client as every other request; a format the system cannot play
  opens through Quick Look. *Built:* both. *Not built:* the file is fetched whole before the first play, because the
  operation that serves it takes no byte range; a format that cannot play does not say which it is. Acceptance: an
  hour-long recording starts playing before a tenth of it has been fetched. *Tests:*
  `fichero/Tests/Unit/general/Views/Preview/MediaStreamPreviewTests.swift`,
  `fichero/Tests/Unit/general/Views/Preview/EditorViewDisplayRoutingTests.swift`.
- `av.view.the-transcript-is-beside-the-player` — **[GAP]** (#975) a recording with a transcript shows it under the
  player as timed lines; the line being spoken is highlighted and kept in view, and clicking a line plays from its
  start. Today a recording opens as the player alone and its text is shown nowhere in the source pane. Acceptance:
  with a transcript of three lines, playing to the second line's start highlights the second line, and clicking the
  third moves the player to its start. *Test:* to write, RecordingTranscriptViewTests
  (fichero/Tests/Unit/general/Views/Preview/).
- `av.view.no-transcript-says-so` — **[GAP]** (#975) a recording with no transcript shows, under the player, that it
  has none, the importer's sentence, and Transcribe…, which runs the shipped recipe on it. Today the sentence is
  stored and not shown (`importer.format-coverage-gaps`). Acceptance: the button starts one run on that recording,
  and the lines replace the empty view when it ends. *Test:* to write, RecordingTranscriptViewTests
  (fichero/Tests/Unit/general/Views/Preview/).
- `av.view.reader-and-inspector` — **[GAP]** (#975) in the Reader a transcript is a reading whose lines show their
  start time, and clicking a time plays from it; the Inspector shows the recording's length, format and size, the
  reading's tool, model and language, and for a selected line its times, speaker, marks and links. Today the Reader
  shows a transcript as plain text and the Inspector says nothing of time. Acceptance: selecting a line in the Reader
  shows its start and end in the Inspector. *Test:* to write, RecordingReaderTests
  (fichero/Tests/Unit/general/Views/Reader/).

## Build order

Not here: the time-span segment (`source/segments-and-geometry.md`), the runtimes (`ai/local-runtimes.md`), the
palette's gate (`source/recipe-tools.md`), showing the importer's sentence elsewhere (`importer/importer.md`).

### Stage 1 — The tools tell the truth

#### Step 1.1 — A transcript keeps its times and is one kind of reading
- Behaviours: `av.transcribe.the-transcript-is-timed`, `av.transcribe.one-kind-of-transcript`, `av.transcribe.a-recording-becomes-text`
- Tests: test_a_whisper_transcript_keeps_its_times (fichero-server/tests/unit/workflows/, to write); test_an_imported_and_a_made_transcript_are_one_kind (fichero-server/tests/unit/loaders/, to write)
- Size: M

#### Step 1.2 — A video's sound in its language; a failed video saves nothing
- Behaviours: `av.video.sound-in-its-language`, `av.video.a-failure-is-said-not-saved`, `av.video.described-and-transcribed`
- Tests: test_video_sound_uses_the_steps_language, test_a_failed_video_saves_nothing (fichero-server/tests/unit/workflows/, to write)
- Size: S

#### Step 1.3 — Start transcribes a recording; the two flags are read
- Behaviours: `av.recipe.transcribe-audio-ships`, `av.recipe.release-state`
- Tests: test_start_transcribes_a_recording (fichero-server/tests/unit/recipes/, to write); fichero/Tests/Unit/general/Views/Workflow/WorkflowInspectorPaletteGateTests.swift (changed)
- Size: S

### Stage 2 — Lines in time (after `source.segment.time-span`)

#### Step 2.1 — Each timed line is a segment of the recording
- Behaviours: `av.segments.a-timed-line-is-a-segment`
- Tests: test_a_transcript_line_is_a_time_segment (fichero-server/tests/unit/workflows/, to write)
- Depends on: 1.1
- Size: M

### Stage 3 — The source view

#### Step 3.1 — The transcript under the player, and the empty state
- Behaviours: `av.view.the-transcript-is-beside-the-player`, `av.view.no-transcript-says-so`
- Tests: RecordingTranscriptViewTests (fichero/Tests/Unit/general/Views/Preview/, to write)
- Depends on: 1.1
- Size: M

#### Step 3.2 — A recording starts playing before it is fetched whole
- Behaviours: `av.view.a-recording-plays-in-place`
- Tests: fichero/Tests/Unit/general/Views/Preview/MediaStreamPreviewTests.swift (extended)
- Size: M

#### Step 3.3 — The Reader and the Inspector show time
- Behaviours: `av.view.reader-and-inspector`
- Tests: RecordingReaderTests (fichero/Tests/Unit/general/Views/Reader/, to write)
- Depends on: 2.1, 3.1
- Size: M

## Test matrix

| Layer | Needed | What | Where |
|---|---|---|---|
| Pure rule (Python) | y | timed lines from Whisper, one kind of transcript, a video's failure | `fichero-server/tests/unit/workflows/`, `fichero-server/tests/unit/loaders/` |
| API (Python) | y | Start on a recording; lines as segments | `fichero-server/tests/unit/recipes/`, `fichero-server/tests/unit/workflows/` |
| App (Swift) | y | the transcript under the player, seeking, the empty state, the Reader and the Inspector | `fichero/Tests/Unit/general/Views/Preview/`, `fichero/Tests/Unit/general/Views/Reader/` |
| CLI and MCP | n | no operation of its own: the tools run as recipe steps | — |

## Open questions for the owner

1. **Where the transcript sits.** Under the player in the source pane (drafted here), or in the Reader pane with the
   player alone in the source pane, as a page's image and its reading sit side by side. Recommended: under the
   player for audio, where the source pane is otherwise empty; in the Reader pane for video.
2. **Speakers.** `source/segments-and-geometry.md` says hands become speakers. No tool tells speakers apart today;
   only an imported subtitle file can name one. Is telling speakers apart part of this spec's first build?
   Recommended: no; the field is kept and shown when a file gives it.
3. **Video as one tool.** Describe Video both describes and transcribes. Recommended: the sound of a video is read by
   Transcribe Audio, as any recording's is, and Describe Video only describes, each frame with its time.
4. **The formats the system cannot play.** Six import and do not play in place. Recommended: Fichero Server makes a
   playable copy on import, as it makes a display picture of a large image; until then the view says which format
   it is.
5. **Release state.** Audio is alpha and video dev. Recommended: both stay so until Stage 3 lands, then audio is
   released and video follows its question 3.

## Sources

- The Fichero Server surface review of 2026-12-10 (Spec coverage, Where each app-todo lives in the app, Target
  organization) and its coverage table.
- The code at `344da60db1`: `workflows/tools/audio_transcribe.py`, `audio_base.py`, `video_describe.py`,
  `video_base.py`, `llm/whisper_runtime.py`, `loaders/transcript_loader.py`, `importers/ingest.py`,
  `recipes/start.py`, `recipes/runner.py`, `MediaStreamPreview.swift`, `EditorView.swift`,
  `ReaderArtifactMenu.swift`.
