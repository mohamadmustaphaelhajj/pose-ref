# Dataset schema

Each row represents one competition attempt. Identify it by meet, division, group, athlete ID, lift type, and attempt number (1–3). Record the attempted weight in kg, the official verdict (`good_lift` or `no_lift`), and the official results URL.

A video match requires the same athlete, lift, attempt number, and loaded weight, checked against the full-session footage. Store the video URL and start/end offsets in seconds. Include the setup and follow the attempt through the bar return or early termination. Record missing evidence explicitly. A matched clip must have a positive duration.

Record camera view, obstructions, down signal, bar return, verdict cues, and whether a reviewer can make the call from the clip. Record failure phase only if visible and a rule violation only if supported by evidence. Keep footage reuse status separate from the official verdict. Publish clip references first and include downloadable media only where redistribution is permitted.

## Manama candidate manifest

[manama-2024-m61a.csv](manama-2024-m61a.csv) contains official result labels for the selected session. `video_status=pending` means the replay listing is identified and the individual attempt is awaiting verification. Set it to `matched` after confirming the offsets, or `unavailable` if the attempt cannot be located or reviewed. Leave observational fields blank until reviewed. See the [source audit](source-audit.md).

To regenerate the initial manifest, save the official results page as HTML and run the Python standard-library importer. It writes to a new file so that it cannot overwrite video annotations.

```sh
python scripts/import_manama.py /path/to/results.html /path/to/fresh-manifest.csv
```

## Paris replay manifest

[paris-2024-m102a.csv](paris-2024-m102a.csv) contains matched attempts and approximate offsets for the exact replay file listed in each row. The visual observations use half-second samples around the lift and fifth-of-a-second samples around the ending verdict overlay. `no_current_verdict_overlay_observed` describes that screen. It does not establish the absence of other cues such as audio or scoreboard text. `not_needed` in `down_signal` denotes an obvious miss for which the signal was unnecessary to establish the observed failure. Blank fields and `unreviewed` indicate missing annotations. See the [Paris source audit](paris-source-audit.md).

The [referee review protocol](referee-review.md) describes how to prepare and rate the 32 Paris clips.

[Sources for expanding the dataset](source-expansion.md) lists a reusable source of Olympic verdicts and a separate clean-and-jerk video dataset.

## Phase 2 candidates

[Paris candidates](paris-2024-candidates.csv) extends the IWF manifests to all 10 Paris divisions. The [Olympic verdict index](olympic-verdict-index.csv) is a separate lookup for finding candidate attempts. Follow the [Phase 2 dataset workflow](phase-2.md) for coverage reports, source attribution, and evaluation splits.

The [Rio women’s 48 kg manifest](rio-2016-w48a.csv) adds a second replay meet. See the [Rio source audit](rio-source-audit.md) for the exact replay file and matching notes.
