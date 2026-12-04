# Lesson five dialogue production

These are source-bound production scripts, not completed videos. No duration,
voice acceptance, synchronization or publication is implied by their existence.

Every final film must exceed 90 seconds with substantive narration and teaching
steps. Do not pad a short clip with silence, repeated frames or slower playback to
meet that condition. Use the accepted teacher/student voices through the current
free TTS workflow; never train a voice model for this task.

Read source pages before recording. Use Persian subtitles with explicit استاد /
شاگرد labels, but omit role labels from the spoken text sent to TTS. Keep formulas
and code LTR, Persian RTL. Keep source slide media and attribution intact. Put the
course teacher in the site header and the presenter in its footer rather than
covering source slide content.

Each turn records the slide range and a concrete visual action. Render timings
must come from the resulting audio, then align captions and animations to those
measured timings. `target_seconds` is a planning hint, never measured duration.

Root coordinates TTS browser access and reader integration. The seven new IDs are
s05-translation-dialogue, s05-local-features-dialogue,
s05-convolution-dialogue, s05-channels-dialogue, s05-pooling-dialogue,
s05-training-dialogue, s05-lenet-dialogue.

## Narration and rendering inputs

`prepare_timeline.py --audio-dir AUDIO --output STAGE` expects ten WAV files per
film in `AUDIO/<film-id>/001.wav` through `010.wav`. It measures each turn with
ffprobe and fails if substantive narration does not exceed 90 seconds. Clause
captions use measured speaker boundaries and proportional clause timing; review
and adjust clause boundaries before calling synchronization final.

On a remote runner with FFmpeg and the repository Playwright dependencies,
`node render.mjs TIMELINE SLIDES OUTPUT SITE` composes a draft from those measured
turns. `SLIDES/001.png` etc must be generated from the pinned source PDF; its
`manifest.json` has `source_sha256` and a `page_image_sha256` object keyed by page
number. Both PDF identity and individual image hashes are verified. The renderer
stops on clipped narration rather than silently cropping it. It deliberately
produces a draft slide/card sequence: topic-specific code/numerical animations
and final visual/listening acceptance remain work to complete.

## Whole-film multi-speaker audio

One actual narration WAV per film is supported. Listen and mark the ten turn
boundaries as `[0, end_turn_1, ..., end_turn_10]` in a JSON file, then run:

```
python3 deep-learning/animations/s05-dialogues/prepare_full_audio.py \
  --script deep-learning/animations/s05-dialogues/convolution.json \
  --audio /remote/path/convolution.wav --timings /remote/path/boundaries.json \
  --output /remote/path/stage
```

The final boundary must match measured audio length within 0.15 seconds. The
renderer uses the whole audio without changing its speed. Each narration turn
has three explicitly mapped animation steps; production directions remain in
metadata and are not printed on the public video.

`scenes.mjs` draws seven topic-specific canvas scenes. Convolution and pooling
use the actual source arrays. Translation/local-feature grids and the channel
and gradient counting examples are marked as educational constructions. The
LeNet parameter count and standard MNIST counts are source facts. Actual model
accuracy or training curves are never synthesized here.

Executed numeric checks: convolution matches the page notebook, pooling matches
the source notebook, and the educational shared-weight gradient of 20 agrees
with central finite difference. Syntax checks passed. These do not establish
rendered visual correctness, listening acceptance or completed videos.

## Remote batch render with individual turns

On a remote runner with Node, Chromium, FFmpeg and Poppler, serve the checked-out
repository root over HTTP and run the batch driver after all 70 narration files
are available:

```sh
python3 deep-learning/animations/s05-dialogues/render_all.py \
  --pdf deep-learning/assets/danna/spring-2026/s05.pdf \
  --audio /path/to/audio --work /path/to/render-work \
  --site http://127.0.0.1:8000
```

`prepare_source_pages.py` checks the PDF hash against every script and renders
only referenced pages. Each output PNG receives an individual SHA-256 in the
manifest checked by the renderer. The driver checks that every turn file exists,
measures every turn and fails if the combined narration does not exceed 90
seconds. Its `media` folder contains seven MP4 and VTT pairs; the technical
report does not replace a review of narration, source fidelity or visual timing.

If there is one WAV per film instead, use `--timings /path/to/timings`; each
file is named `<film-id>.wav`, and each reviewed timing file `<film-id>.json`
contains the array `[0, end_of_turn_1, ..., end_of_turn_10]`. To suggest review
points, `propose_turn_boundaries.py --audio INPUT --output CANDIDATES.json`
finds long pauses. Its output is not a speaker diarization and is intentionally
not accepted as a reviewed timing array: listen, correct every boundary, and
save the array separately.

`generate_piper_turns.py --models /path/to/models --output /path/to/audio` is an
optional offline draft generator using separately supplied Gyro and Mana Piper
models. This does not establish that they match any approved Gemini voices;
check model licensing and voice quality before using its output.

Use `--film s05-translation-dialogue` to render one completed film independently;
repeat `--film` to select multiple films. Omit it to require all seven.
