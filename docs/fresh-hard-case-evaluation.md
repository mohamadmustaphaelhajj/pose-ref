# Fresh completed-looking no lifts

This evaluation measures whether Pose-ref passes official clean-and-jerk no lifts that visibly reach a plausible upright overhead hold and then lower the bar. The collection target is 20–30 such no lifts with comparable good-lift controls across unused meets. Freeze the clip list and annotations before scoring.

## Source checks

| Source | What the review established |
| --- | --- |
| [Santiago 2023 men's 89 kg replay listing](https://www.youtube.com/watch?v=o9K4-zZir7E) · [Official IWF results](https://iwf.sport/results/results-by-events/results-by-events-2018-2025/?event_id=590) | Indexed 41 official clean and jerks across 14 athletes, including 13 no lifts. None of the athlete IDs appear in the earlier benchmark. The uploaded MP4 shows the snatch session. It reaches the clean-and-jerk title card at about 1:39:25 and ends at 1:39:49 with 51 seconds on the clock and an empty platform. This copy yielded zero clean-and-jerk matches. The YouTube listing returned HTTP 403 from the evaluation environment. |
| [2026 Asian Games men's 95 kg](https://sports.cctv.com/2026/09/28/VIDEhf1gFxNLH2BjaUUaPnIw260928.shtml) and [women's 77 kg](https://sports.cctv.com/2026/09/27/VIDErntmFJE55lX1JVxrEHHP260927.shtml) | CCTV lists full finals. Its player reported that playback was unavailable in the evaluation region. |
| [2026 Chinese nationals men's 65 kg](https://sports.cctv.com/2026/04/21/VIDE5mpeXjk7IUZqpzcopTLE260421.shtml) | CCTV lists a full final and reported the same regional playback restriction. |
| [German second-division final](https://sporteurope.tv/bvdg/esn-german-weightlifting-bundesliga-finale-2-liga) | The replay page returned HTTP 403. |
| [2011 Worlds candidates](../data/2011-worlds-clean-jerk-candidates.csv) | The streams for the three official no-lift candidates returned HTTP 403. The low-resolution preview frames suggest losses of control. No completed-looking attempt was verified at replay quality. |
| [Athens 2004 men's +105 kg](https://archive.org/details/olympiakisat-ateena-2004-miesten-painonnosto-105kg) | The failed lifts inspected in the playable edit show visible misses. The current IWF page also has placeholder attempt weights in this division. |

This search yielded zero verified completed-looking no lifts from an unused meet. The Santiago index is ready to join against footage of the clean-and-jerk portion. A different sanctioned meet replay plus its official attempt sheet would also allow the audit to proceed. [Santiago attempt inventory](../data/santiago-2023-m89a-candidates.csv)

## Prepare the paired evaluation

1. Use the athlete name, attempt number, and loaded weight to match each lift to its official record. Review the raw action and record the observable finish. Use the official verdict as the target and keep the visual observation as separate metadata.
2. Match each completed-looking no lift to a good lift from the same session with a comparable view of the catch and finish. Prefer the same athlete when both clips have comparable views. Record both source intervals and IDs. Check roster aliases against the earlier cohorts, especially when source federations use different identifiers.
3. Use the existing [manifest schema](../data/README.md) and add `split=test`, the canonical `clip_id` from `scripts/dataset.py`, `case_type`, `finish_view`, and `control_clip_id`. Use `case_type=completed_looking` on each no lift and put the visible evidence in `failure_observation`. Leave the case fields blank on good lifts except for the shared `finish_view`. Each good-lift control appears once in the manifest even when two cases reference it.
4. Prepare each source interval as a silent MP4, masking visible verdict graphics without covering the athlete. Store each prepared clip as `CLIPS/test/<clip_id>.mp4`. Use the original replay URL and offsets in the manifest for provenance.

## Score with the existing cutoff

Use the original MediaPipe Lite weights and the expanded Paris, Rio, and London track cache described in the [overhead-control benchmark](overhead-control.md).

```sh
python scripts/score_fresh_hard_cases.py \
  /path/to/audited.csv /path/to/clips /path/to/expanded-tracks.npz \
  /path/to/pose_landmarker_lite.task /path/to/fresh-results
```

The runner reproduces the Paris fit and the Rio cutoff for 29 automated decisions. It scores the fresh cases without tuning on them and reports false passes, false rejections, and reviews by case and control group. Good-lift controls are counted once. This runner reproduced the previous six Tokyo predictions in a regression check. Those Tokyo attempts remain part of the previous cohorts.
