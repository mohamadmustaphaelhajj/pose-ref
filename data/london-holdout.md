# Reserved London 2012 holdout

Reserve the London 2012 women's 75 kg and men's 77 kg Group A sessions for an independent competition-level evaluation. Keep the London clips and labels outside model fitting, architecture selection, and threshold setting. Both sessions have a viewable replay and current IWF attempt records. The indexed IWF athlete IDs have zero overlap with the 128-row Paris and Rio pilot manifest. [IWF results](https://iwf.sport/results/results-by-events/results-by-events-upto2018/?event_id=214) · [Replay collection](https://archive.org/details/2012_London_Olympics_Weightlifting)

| Session | Snatch good / no lift | Clean and jerk good / no lift | Total |
| --- | ---: | ---: | ---: |
| [Women 75 kg](london-2012-w75a.csv) | 15 / 6 | 13 / 5 | 39 |
| [Men 77 kg](london-2012-m77a.csv) | 10 / 9 | 8 / 8 | 35 |
| Total | 25 / 15 | 21 / 13 | 74 |

The manifests follow the current IWF records. The archival broadcasts may include athletes or historical standings that differ from those records after results revisions. The full replay files were verified against the Internet Archive SHA-1 values. The footage review matched athlete, attempt number, and weight, excluded replay angles, and decoded each retained interval.

The [frozen evaluation manifest](london-holdout-v1.csv) contains 72 visible attempts, with 46 good lifts and 26 no lifts. The source manifests also record two official no lifts where the clock expired while the athlete remained backstage. Both lack lift motion and were excluded before model evaluation. No model predictions have been generated for London.

Save the IWF results page and reproduce the indexes with the session importer.

```sh
python scripts/import_london.py /path/to/london-iwf.html w75 /path/to/london-w75.csv
python scripts/import_london.py /path/to/london-iwf.html m77 /path/to/london-m77.csv
```

Prepare the local test clips with audio removed and the BBC lower-left attempt graphic masked. Venue displays, the separate countdown graphic, and camera changes can remain visible.

```sh
python scripts/prepare_pilot_clips.py data/london-holdout-v1.csv /path/to/london-clips \
  --london-men-77 /path/to/men77.mp4 --london-women-75 /path/to/women75.mp4
```

## Original pose CNN evaluation

The first London run uses the original pose CNN trained on 48 Paris attempts with seed 42. The saved classifier SHA-256 is `30cabafbffbdcabbfcdd7bf5ece9c7362452de1ce766a8f6e1794d25f091835c`. Inference reuses the original MediaPipe pose asset and normalization. The fixed review policy defers a clip when the top softmax score is below 0.60 or fewer than half its sampled frames have usable pose landmarks. The London labels are used by the scoring step after prediction files are saved.

```sh
python scripts/predict_pose.py data/london-holdout-v1.csv /path/to/london-clips /path/to/new-run \
  --weights /path/to/pose_landmarker_lite.task --checkpoint /path/to/original-pose/classifier.pt
python scripts/score_pilot.py data/london-holdout-v1.csv /path/to/new-run/predictions-with-review.csv
python scripts/score_pilot.py data/london-holdout-v1.csv /path/to/new-run/predictions.csv
```

### Results with the fixed review policy

| Lift | Correct / decided | False passes / official no lifts | False rejects / official good lifts | Deferred / all attempts |
| --- | ---: | ---: | ---: | ---: |
| Snatch | 22/30 (73.3%) | 0/14 | 8/25 | 9/39 |
| Clean and jerk | 16/25 (64.0%) | 0/12 | 9/21 | 8/33 |
| Overall | 38/55 (69.1%) | 0/26 | 17/46 | 17/72 |

Decision coverage was 55/72 (76.4%). Fourteen of the 17 deferred clips had pose coverage below 50%. The model decided 28 of 33 men's 77 kg attempts and 27 of 39 women's 75 kg attempts, with 20 and 18 correct verdicts respectively.

With a verdict forced on every clip, overall accuracy was 47/72 (65.3%), with 27/39 correct snatches and 20/33 correct clean and jerks. The model falsely passed one of 26 no lifts and falsely rejected 24 of 46 good lifts. An always-good prediction would get 46/72 (63.9%) on London and pass all 26 official no lifts. The forced-verdict Rio benchmark was 40/52 (76.9%). London comprises two divisions and is now an observed benchmark for future work.

As a checkpoint check, the inference runner reproduced eight original Rio predictions, scores, and pose-coverage values exactly. The run generated both London prediction CSVs before scoring either policy.

## Pose coverage follow-up

The low-coverage review sampled six frames from each of the 14 London clips below the 50% cutoff. Close-ups often left the athlete's hips outside the frame. Nine of the 17 false rejects had usable pose landmarks in at least 90% of sampled frames, so tracker coverage accounts for only part of the problem.

The optional retry uses the MediaPipe Full task on clips below 50% coverage. For the retry, all four hip and shoulder anchors must be visible and inside the image. The model uses the retry track only when it reaches 50% coverage. The classifier checkpoint and review thresholds stay the same. [MediaPipe Full task](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task)

```sh
python scripts/predict_pose.py data/london-holdout-v1.csv /path/to/london-clips /path/to/retry-run \
  --weights /path/to/pose_landmarker_lite.task --retry-weights /path/to/pose_landmarker_full.task \
  --checkpoint /path/to/original-pose/classifier.pt
```

The Full task used here has SHA-256 `5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1`. All 52 Rio clips passed the original coverage check, and both Rio prediction CSVs reproduced byte for byte with retry enabled. The London comparison reuses the observed holdout and measures changes on those clips.

The optional `--review-checkpoint` flags a disputed rejection for review when the second checkpoint scores a good lift at 0.60 or higher and the original track meets the coverage cutoff. This experiment uses the saved [expanded pose CNN](../docs/pilot-models.md#expanded-paris-training-run) trained on 75 clips as the second checkpoint. Automatic passes still come from the primary model. The second checkpoint scores the original track even when pose retry is enabled.

On the Rio development clips, disagreement review sent 16 additional attempts to review. Seven were false rejects and nine were correct rejects. False passes stayed at 3/25, and coverage fell from 49/52 to 33/52. A clean-and-jerk threshold sweep also showed a tradeoff. With the original scores, lowering the good-lift cutoff from 0.60 to 0.40 correctly passed one additional lift and falsely passed one additional no lift.

| London policy | Correct among decided | False passes | False rejects | Deferred |
| --- | ---: | ---: | ---: | ---: |
| Original | 38/55 | 0/26 | 17/46 | 17/72 |
| Tracker retry | 40/57 | 0/26 | 17/46 | 15/72 |
| Disagreement review | 38/50 | 0/26 | 12/46 | 22/72 |
| Both options | 40/52 | 0/26 | 12/46 | 20/72 |

The retry raised three clips above the coverage cutoff. Two official snatch no lifts received correct verdicts, and one attempt still went to review based on score. Disagreement review moved five valid lifts from automatic rejection to review. With both options, the model correctly decided 24 of 30 snatches and 16 of 22 clean and jerks. Both options are opt-in.

To reproduce the combined result, add `--review-checkpoint /path/to/expanded-pose/classifier.pt` to the retry command and score the review CSV.
