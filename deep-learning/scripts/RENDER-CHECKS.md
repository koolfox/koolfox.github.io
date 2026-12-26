# Spring 2026 reader checks

Use a built Pages tree, including the local fonts, 21 original PDFs, page manifests,
translations and split pages. The checkout must have the matching source PDFs and
the locked browser-test dependencies installed. Requires Python 3.11+, Node and
Playwright Chromium (or an installed Chrome with `--channel chrome`).

```sh
python3 deep-learning/scripts/check_slide_renders.py \
  --artifact "$BUILD/deep-learning" --output "$HOME/slide-review/run-01" --channel chrome
```

The output directory must be new and outside both trees. The checker uses a
temporary loopback server, loads the real reader in order, and saves the two
visible panes, hashes and diagnostics. The default viewport is 1920x1080 at DPR 1.
Run separately with `--viewport 1366x768` for a different projector size. The
elapsed time includes instrumentation and the first full reference load per lesson.
Do not publish the private captures or treat these timings as site speed.

- Open `render-review.html` locally. Filter by failure, review category or retry.
  Enter the global page number or select a lesson/page pair. Use the arrow keys
  to move. Click the picture for full size. Orange outlines are candidate regions
  from the source layout, red outlines are measured differences or offending boxes.
  The label list pairs source text with existing translations. A figure region
  can contain several words. It does not identify a faulty word by itself.
- `repair-queue.csv` lists open items, locations and evidence keys. Inspect the
  recorded figure before changing its data. Split source and translated phrases
  at the same boundaries. The optional `image_text[].regions` holds zero-based
  part, rows and normalized [left, top, right, bottom] in slide coordinates.
  The region is bound to the translation digest. Regenerate anchors with
  `figure_anchors.py` from the matching OCR records and rebuild the reader.
  The runtime checks the surface, contrast, collisions and fit before replacing ink.
- `render-review.json` provides counts, per-page hashes, retry history and the
  decision. A partial run or hard failure returns 1. Open reviews return 2.
  Zero requires a complete course with no failed or outstanding review pages.
  `reviewedAll` separately records whether every page has an explicit approval.
- A fresh browser automatically repeats failed pages once unless `--no-retry`
  is given. Preserve both directories. For an unchanged build use `--retry`.
  For a data-only fix, run the checker on the rebuilt artifact with
  `--only 1034,1035` into a new directory. A subset intentionally returns 1.
  Merge the evidence with `--repair` after all changed pages have been rendered.
  Use a new full pass after changes to the reader, dependencies, HTML, fonts,
  browser, reference PDFs or viewport. The report verifies the three main
  reader assets, page manifest identities and payload hashes on repair.
  Capture the original and repaired output on the same trusted build host.

```sh
python3 deep-learning/scripts/render_review.py "$HOME/slide-review/run-01/rendered" \
  --artifact "$BUILD/deep-learning" --repair "$HOME/slide-review/fix-01/rendered" \
  --output "$HOME/slide-review/combined"
```

Repeat `--retry DIR` for any additional original retry directories before repairs.
For a fix with an automatic retry, include its retry directory as another repair.
Export decisions from the report and supply `--decisions PATH` when rebuilding it.
Browser-local selections are provisional. The CLI ignores a decision when the
snapshot, text geometry, source, payload, viewport, reader assets or browser no
longer match. A hard failure cannot be approved. Fingerprints detect stale evidence,
not malicious editing. The checker never publishes changes.

The PDF comparison uses a second document opened from the verified whole file in
the same PDF.js renderer. Any channel difference over 8 fails the page. The
composited figure comparison masks translated text and known replacements, allows
two pixels of displacement, and flags more than max(30, 0.3% of checked pixels)
unmatched pixels. Color presence is a coarse test. Word checks use normalized
Persian substrings. Mathematical literals, ambiguous labels, references and
text inside images can still require review. A technical pass cannot establish
semantic correctness or certify other browsers and displays.
