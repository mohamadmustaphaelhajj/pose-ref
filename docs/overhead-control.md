# Overhead control for clean-and-jerk verdicts

This model uses five pose features from each clean and jerk. It measures total time with both wrists raised above the shoulders, the longest continuous raised segment, time overhead with projected arm extension, and median wrist height and extension during the longest segment. Each frame must have visible shoulder, elbow, and wrist landmarks to contribute to those features. An L2-regularized logistic model maps the resulting five numbers to a verdict score. The model uses the same 48-frame tracks and the existing 50% torso visibility cutoff.

## Previously evaluated sessions

The pose CNN scores in this table use its original checkpoint. The overhead-control model uses the 45 eligible tracks in the [original 46-clip Paris clean-and-jerk manifest](../data/clean-jerk-train-v1.csv). The models are compared at the same number of automated decisions. Rio was used to set the review coverage and both sessions had been examined before this experiment.

| Model | Rio correct of 29 | Rio false passes | London correct of 25 | London false passes |
| --- | ---: | ---: | ---: | ---: |
| Saved pose CNN | 20 | 1 | 16 | 0 |
| Overhead control | 27 | 2 | 19 | 0 |
| Overhead control, expanded Paris training | 27 | 2 | 21 | 0 |
| Overhead control, separate cutoffs fitted on Rio | 22 | 0 | 16 | 0 |

With the symmetric threshold taken directly from Rio, the original overhead model made 19 correct London calls in 22 decisions. The expanded model made 20 correct London calls in 23 decisions. Both had zero false passes. The two Rio false passes were Chen Wei-Ling's first two attempts, which both showed an overhead hold. The five features cannot establish the rule behind those outcomes. Fitting separate no-lift and good-lift cutoffs on Rio reduced false passes but rejected seven official good lifts in that same session. Using whichever MediaPipe model, Lite or Full, gave more visible arms produced the same verdicts on these two sessions with the original training set.

## New London men's 94 kg evaluation

All 27 Group A clean and jerks with an official attempt verdict were matched to live lifting windows in the BBC replay. This adds nine athletes who appear in none of the earlier clean-and-jerk manifests. The session contains 15 good lifts and 12 no lifts. Attempt identity was checked against the broadcast's athlete and attempt graphics, the scoreboard, and the live lifting order. The models and the cutoff procedure were chosen before scoring this session. The 94 kg division is a new session from a meet already used in development. [Holdout manifest](../data/clean-jerk-london-m94-v1.csv)

The expanded training set adds 22 matched clean and jerks from the Paris women's 81 kg session, with 13 good lifts and nine no lifts. Nineteen of the new clips met the pose cutoff, bringing the usable training count to 64 of 68. Paris remains the sole training meet for both overhead models. [Expanded training manifest](../data/clean-jerk-train-v2.csv)

| Model and decision policy | Correct | False passes | False rejects | Reviews |
| --- | ---: | ---: | ---: | ---: |
| Saved pose CNN, original cutoff | 20 | 0 | 4 | 3 |
| Overhead control, matched coverage | 24 | 0 | 0 | 3 |
| Overhead control, cutoff from Rio | 24 | 0 | 1 | 2 |
| Expanded overhead control, matched coverage | 24 | 0 | 0 | 3 |
| Expanded overhead control, cutoff from Rio | 24 | 0 | 0 | 3 |

At matched coverage, both overhead models correctly decided four attempts that the saved CNN misclassified or deferred, and retained all 20 of its correct decisions. The expanded model recovered the matched-coverage result with its fixed Rio cutoff, which also facilitates scoring a single clip. Zero false passes on this sample of 12 official no lifts warrants confirmation on footage from another meet.

## Reproduce

Use the pose-track cache from the [previous benchmark](clean-jerk-evidence.md), or extract it from the local clips using `compare_clean_jerk.py --clips` as described there. The optional `--full-tracks` argument accepts a second cache produced from the same manifests with the Full weights.

```sh
python scripts/compare_overhead_control.py \
  data/clean-jerk-train-v1.csv data/clean-jerk-rio-v1.csv data/clean-jerk-london-v1.csv \
  /path/to/local/tracks.npz /path/to/local/overhead-results
```

The matched policy ranks clips by distance from the verdict boundary and retains a specified number of automated calls. The fixed policy uses the chosen Rio score cutoffs directly on the repeat set. For the asymmetric policy, the development false-pass budget defaults to one, matching the saved CNN's observed count. The selection minimizes total development errors among cutoff pairs at the requested coverage and within that budget.

For the new session, extract local test clips with `prepare_pilot_clips.py data/clean-jerk-london-m94-v1.csv /path/to/clips --london-men-94 /path/to/replay.mp4`. Prepare tracks with the Paris, Rio, and 94 kg manifests as the three input cohorts. Pass the same manifests and track cache to `compare_overhead_control.py` with `--repeat-decisions 24`. Use the v2 Paris manifest and its corresponding local training clips to reproduce the expanded run.
