# Denser tracking around the clean-and-jerk finish

The added tracking features did not improve verdicts on the difficult cases. Keep the expanded overhead-control model as the reference. It made both of its previous false passes on Rio again, while the dense variants introduced three additional false rejections.

## Experiment

An automatic window uses the first frame of the longest sustained raised-wrist interval in the 48-frame pose track. It starts about one second before that estimate where possible, with up to six seconds of footage. If fewer than two consecutive raised-wrist samples are available, the window uses the end of the clip. The procedure uses pose only. Of the 31 annotated hard cases, 26 windows overlapped at least 98% of the manually marked interval. All three of the remaining completed-looking cases had partial coverage. [Paired hard cases](clean-jerk-hard-cases.md)

MediaPipe Lite tracks the selected video at 12 frames per second and 640 × 360 pixels. The added arm features measure increases in projected elbow extension around the catch and maximum flexion followed by re-extension overhead. The sparse variant samples every fourth frame from those same tracks. The plate variant also measures vertical movement of the candidate plate-pair center relative to the wrist midpoint. It produced a candidate on 94.6% of overhead frames in the original cohorts. Those detections have no measured localization accuracy, and a missing plate range defaults to zero. All variants fit the same 64 eligible Paris attempts with the same regularized logistic model and the existing torso visibility requirement.

## Results at matched coverage

| Model | Rio correct of 29 | Rio false passes | London correct of 25 | London 94 kg correct of 24 |
| --- | ---: | ---: | ---: | ---: |
| Expanded overhead control | 27 | 2 | 21 | 24 |
| Overhead + sparse arm motion | 27 | 2 | 21 | 24 |
| Overhead + dense arm motion | 24 | 2 | 20 | 24 |
| Overhead + dense arms and plate estimates | 24 | 2 | 20 | 24 |

All four models passed Chen Wei-Ling's first two attempts and her officially good third attempt. The denser traces show short projected elbow-angle changes on these lifts. Estimates from this camera view and the small set of completed-looking examples provide limited evidence for deciding whether such movement distinguishes an official no lift. No London model made a false pass at matched coverage.

## Tokyo evaluation with the Rio cutoffs

The edited Tokyo men's 109 kg replay yielded six complete matching clean and jerks from four athletes absent from all prior benchmark cohorts. The audit assigned clips from the visible athlete, weight, and attempt number and used the official IWF verdicts. The session lists 20 clean and jerks from nonoverlapping athletes, so the video covers only part of that cohort. The six matched attempts include two good lifts and four no lifts, all with a visibly unsettled finish or failed jerk. Tokyo was held out from fitting and cutoff selection. [Tokyo manifest](../data/clean-jerk-tokyo-m109-v1.csv)

| Model | Correct | False passes | False rejects | Reviews |
| --- | ---: | ---: | ---: | ---: |
| Expanded overhead control | 5 | 0 | 0 | 1 |
| Overhead + sparse arm motion | 5 | 0 | 0 | 1 |
| Overhead + dense arm motion | 3 | 1 | 0 | 2 |
| Overhead + dense arms and plate estimates | 3 | 2 | 0 | 1 |

The expanded overhead model rejected all four Tokyo no lifts and deferred one of the two good lifts. The final results use a mask that covers the entire attempt graphic. Extending an initial mask by a few pixels changed individual dense verdicts while leaving the overhead baseline's verdicts identical. This is a small check on a new meet. The Tokyo sample leaves the completed-looking false passes untested.

## Reproduce

Use the three baseline cohorts and two coarse track caches from the [overhead-control benchmark](overhead-control.md). The first cache contains expanded Paris, Rio, and the original London divisions. The second contains expanded Paris, Rio, and London 94 kg. Prepare the separate clip folders with the existing clip extraction workflow.

```sh
python scripts/compare_jerk_tracking.py \
  data/clean-jerk-train-v2.csv data/clean-jerk-rio-v1.csv \
  data/clean-jerk-london-v1.csv data/clean-jerk-london-m94-v1.csv \
  data/clean-jerk-hard-cases-v1.csv /path/to/features.csv \
  --coarse /path/to/london-tracks.npz /path/to/london-m94-tracks.npz \
  --clips /path/to/paris /path/to/rio /path/to/london /path/to/london-m94 \
  --weights /path/to/pose_landmarker_lite.task --output /path/to/results
```

For Tokyo, cut the replay with `prepare_pilot_clips.py` and its `--tokyo-men-109` option. Produce a coarse cache from expanded Paris, Rio, and Tokyo in that order using `compare_clean_jerk.py --clips`. Add `--fresh-manifest data/clean-jerk-tokyo-m109-v1.csv --fresh-features /path/to/tokyo-features.csv --fresh-inputs /path/to/tokyo-clips/test /path/to/tokyo-coarse.npz` to the comparison command. For a rerun on cached features, omit extraction flags and use a new output directory.
