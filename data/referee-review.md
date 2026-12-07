# Paris 2024 referee review

An optional review by a qualified weightlifting referee measures whether the camera view provides enough evidence to make the call. The official result supplies the outcome label. The pilot and dataset work can proceed with those labels while this review is pending. For an independent review, keep the official results and coordinator key private until the scorecard is complete.

With Python 3.11 or newer and FFmpeg with libx264, run the following on a local copy of the audited Internet Archive derivative. The expected file is `Weightlifting - Men's 102kg.ia.mp4` (854 × 480). The generator verifies its SHA-256 digest before applying the offsets. Use a fresh output directory outside the repository. [Replay source and audit](paris-source-audit.md)

```sh
python scripts/prepare_paris_review.py /path/to/replay.mp4 /path/to/phase1-review
```

The `reviewer/` folder contains numbered clips, instructions, and a blank scorecard. The generator randomizes the order on each run. Keep the scorecard and coordinator key from the same run. The clips are silent and the lower-third graphics are covered. Arena scoreboards, recognizable athletes, or reactions can still give the result away. Flag those cases in the scorecard. Footage reuse permission remains unverified. Use the packet for local review with an authorized copy and confirm sharing permission before sending any video files.

<!-- reviewer instructions -->
# Reviewer instructions

Use the clips in their numbered order. Watch each at normal speed first. You can replay or pause the clip. Base your decision on the visible lift and apply the competition rules for the snatch or clean and jerk. The clips are silent, so use the visible down signal when the timing matters.

Fill one row per clip in `scorecard.csv`:

- Enter `good_lift` or `no_lift` in `verdict` when the footage supports a decision.
- Enter `needs_review` when you would need another angle, audio, or missing footage to make the call. Describe the missing evidence in `missing_evidence`.
- Enter `yes` in `recognized_attempt` if you already knew the outcome or a scoreboard, reaction, or other cue gave it away. Otherwise enter `no`.
- Use `notes` for visible faults or other details. Leave fault attribution open when the footage does not support it.

Return the completed scorecard before looking up any competition results.
<!-- reviewer instructions -->

## Reading the results

Join the completed scorecard to the private key by `clip_id`. Report how many clips had enough evidence for a decision and agreement with the official verdict among those clips. Report counts by lift and official verdict. Exclude recognized or revealed outcomes from those rates and give their count. List recurring reasons for `needs_review`, such as a hidden elbow, cropped feet, or an unseen down signal. These ratings describe this pilot session.

Generate the counts from a completed scorecard with the coordinator key from the same run.

```sh
python scripts/summarize_referee_review.py /path/to/scorecard.csv /path/to/coordinator-key.csv
```

A denominator of zero means the rate is undefined.
