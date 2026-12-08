# Clean-and-jerk verdict benchmark

The phase and plate features did not reliably improve the London results. Keep the saved pose CNN as the reference model. The performance of all three new variants varied substantially across three random seeds.

## Clips and training

| Cohort | Attempts | Good lifts | No lifts | Role |
| --- | ---: | ---: | ---: | --- |
| [Paris 2024](../data/clean-jerk-train-v1.csv) | 46 | 18 | 28 | Train |
| [Rio 2016](../data/clean-jerk-rio-v1.csv) | 31 | 14 | 17 | Calibrate review coverage |
| [London 2012](../data/clean-jerk-london-v1.csv) | 33 | 21 | 12 | Repeat evaluation |

Paris spans the men's 102 kg and women's 59 kg and 81 kg divisions. Forty-five clips met the existing 50% pose coverage cutoff. Each variant used the same training clips, labels, 40 epochs, and seeds 42, 43, and 44. The variants use pose coordinates and visibility, add a sequence of phase cues from the pose tracks, and then add candidate plate-pair geometry. The phase cues estimate setup and clean, rack and jerk drive, overhead, and lowering. The plate detector uses candidate colors and symmetry to locate plates around the hands. The verdict model receives geometry and detection availability.

## Results

For each variant and seed, rank the clips with usable pose by the model's verdict confidence and send the remainder to review. The matched-coverage comparisons use 29 decisions on Rio and 25 on London, matching the saved CNN's coverage on these clean and jerks. The table reports the median and full range across seeds. The false-pass columns count official no lifts sent an automatic good-lift verdict.

| Model | Rio correct of 29 | Rio false passes | London correct of 25 | London false passes |
| --- | ---: | ---: | ---: | ---: |
| Saved pose CNN, trained on both lifts | 20 | 1 | 16 | 0 |
| Refit on clean and jerks, joints | 20 (18–23) | 2 (1–5) | 16 (12–18) | 2 (0–2) |
| Joints and phase cues | 23 (19–23) | 3 (2–3) | 16 (14–18) | 1 (0–3) |
| Joints, phase cues, and plate estimates | 23 (19–24) | 2 (2–3) | 15 (14–18) | 1 (0–2) |

Ranking London to reach its target coverage uses the London score distribution. When each seed uses its Rio confidence threshold unchanged, London medians are 15 correct with joints, 16 with phase cues, and 14 with phases and plate estimates. The respective decision counts span 22–24, 22–25, and 23–25 of 33. The plate variant's best London run at matched coverage made 18 correct calls, with seven false rejections, zero false passes, and eight reviews. At the Rio threshold that run made 17 correct calls, with six false rejections, zero false passes, and ten reviews. Both meets had already been used in project development, so the strongest run needs confirmation on a new meet.

### Visual check

The detector produced a plate pair candidate in 62.6% of all sampled frames across the three cohorts. This is detection coverage. To inspect the signal, five completed-looking Paris no lifts and the first listed good lift in each of the three Paris divisions were spot-checked at six evenly spaced frames plus the estimated transitions. The rack and overhead phases were visibly present on all eight clips. The phase sequence found both in six. It missed Álvarez's first attempt and Kim's second. Camera changes also delayed the rack estimate in Ahmed's second attempt. Plate estimates were often visibly near the bar's center in head-on views, while the side view of Kim's second attempt yielded one estimate in 48 frames. Some clips carry a visible scoreboard or verdict graphic, and clip editing and camera changes remain possible confounders. This spot check does not quantify phase timing or localization error.

### Fresh evaluation candidates

The [2011 IWF World Championships inventory](../data/2011-worlds-clean-jerk-candidates.csv) contains 35 distinct candidate attempts across ten divisions. Public upload titles were matched to IWF records on athlete, division, attempt number, and weight, with group checked when indicated by the title. Non-matches and duplicate attempts were dropped, and athlete IDs were checked against the three experimental manifests. The linked attempts carry 32 good lifts and three no lifts in the official results. The sampled stream returned HTTP 403 in this environment, so the candidate footage remains unverified. The whole meet is reserved for future evaluation. A full session with more no lifts would make a better test of the false-pass rate. [IWF results](https://iwf.sport/results/results-by-events/results-by-events-upto2018/?event_id=190)

The next training batch should come from different meets and include matched good lifts and completed-looking no lifts with the same camera views. Annotate rack, overhead position, visible elbow movement, down signal, and return where observable. That supports separate checks on phase and barbell localization and on whether those features improve verdicts.

## Reproduce

Prepare the clips referenced by the three manifests into local directories using the listed offset windows and `<clip_id>.mp4` filenames. Install `requirements-pilot.txt` and use the same MediaPipe Pose Landmarker Lite weights as the [pilot](pilot-models.md). Run extraction and the benchmark together, or omit `--clips` to reuse the tracks with a new output directory.

```sh
python scripts/compare_clean_jerk.py \
  data/clean-jerk-train-v1.csv data/clean-jerk-rio-v1.csv data/clean-jerk-london-v1.csv \
  /path/to/local/tracks.npz --weights /path/to/pose_landmarker_lite.task \
  --clips /path/to/paris-clips /path/to/rio-clips /path/to/london-clips \
  --output /path/to/local/benchmark
```

The benchmark writes aggregate counts to `benchmark.json` and the decisions for each seed and coverage policy to `verdicts.csv`.
