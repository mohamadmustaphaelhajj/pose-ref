# Paris-to-Rio model pilot

Both models learn the binary IWF verdict from the frozen pilot clips. A single model for each approach sees both snatches and clean and jerks. In [pilot split v1](../data/pilot-split-v1.csv), Paris 2024 supplies 48 training attempts and Rio 2016 supplies 52 test attempts. The meet and IWF athlete IDs are disjoint across splits. Training, thresholds, and preprocessing were fixed before scoring Rio. This pilot has no separate validation meet.

## Models

- **Video** uses TorchVision R3D-18 initialized from Kinetics-400 weights. It samples 16 RGB frames across the annotated clip, freezes the stem and first three residual stages, and fine-tunes the final residual stage and a newly initialized classification layer. Batch-normalization statistics stay fixed. It uses eight epochs of AdamW with a learning rate of 0.0003.
- **Pose CNN** uses pretrained MediaPipe Pose Landmarker Lite to extract 15 joints at 48 sample times per clip. For each frame it centers the joints on the hips and scales by the clip's median visible torso length. It feeds horizontal position, vertical position, and visibility through two temporal convolution layers initialized from scratch. It uses 40 epochs of AdamW with a learning rate of 0.001. It has no direct barbell track.
- **Majority** predicts the most common verdict in Paris for every Rio clip. It provides a reference point for both models.

The primary metric forces a binary verdict for each method. The illustrative review policy abstains below a top-class softmax score of 0.60. For the pose model, the policy also abstains when fewer than half of sampled frames have usable hip and shoulder landmarks. The same pose coverage rule excludes low-coverage clips from pose training. The threshold is fixed and the scores are uncalibrated.

## Rio holdout results

Both trainable models used all 48 Paris attempts. The 52 Rio attempts include 25 official no lifts and 27 good lifts.

| Model | Overall | Snatch | Clean and jerk | False passes | False rejects |
| --- | ---: | ---: | ---: | ---: | ---: |
| Paris majority | 25/52 (48.1%) | 8/21 | 17/31 | 0/25 | 27/27 |
| Fine-tuned video | 28/52 (53.8%) | 13/21 | 15/31 | 24/25 | 0/27 |
| Custom pose CNN | 40/52 (76.9%) | 19/21 | 21/31 | 3/25 | 9/27 |

The video model called 51 of 52 attempts good lifts. Its fixed review policy deferred zero attempts. The pose CNN deferred three attempts and got 38 of the remaining 49 correct (77.6% accuracy at 94.2% coverage). It still falsely passed three official no lifts.

All nine pose false rejects were clean and jerks. Each had usable shoulder and hip landmarks in at least 45 of 48 sampled frames. The source notes flag four completed-looking no lifts. The pose CNN falsely passed two, both with good-lift scores above 0.93. The video model falsely passed all four.

The next comparison should add clean and jerk examples with visible clean, jerk, and overhead stabilization, as well as completed-looking no lifts. Reserve a new meet for testing any changes informed by the Rio results.

## Footage review

The [clip preparation step](../data/phase-2.md#frozen-two-meet-pilot) removes audio and masks a lower-third region. Sampled frames still show venue displays and platform indicators in some Paris views, fragments of a Rio lower-third, and cuts to close-ups. These cues, camera changes, and the manually selected clip boundaries can correlate with the verdict. The pose CNN sees only joint coordinates and visibility, though framing and cuts can affect tracking. Rio contributes one women's division, while Paris is mostly one men's division. Treat the score as an exploratory cross-meet result for this split.

## Reproduce locally

Use Python 3.12, FFmpeg, and the local silent clips. The documented run used CPU wheels for PyTorch and TorchVision, FFmpeg 7.1.5, and seed 42. Save the assets and model outputs outside the repository.

```sh
python -m venv /path/to/local-venv
. /path/to/local-venv/bin/activate
python -m pip install torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-pilot.txt
```

| Asset | SHA-256 |
| --- | --- |
| [R3D-18 Kinetics-400 weights](https://download.pytorch.org/models/r3d_18-b3b3357e.pth) | `b3b3357ead25631ec9c57362ff2128a92d0427e01e2cd184951a44380c3f2e9d` |
| [Pose Landmarker Lite](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task) | `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a` |

```sh
python scripts/train_pilot.py video data/pilot-split-v1.csv /path/to/clips /path/to/new-video-run \
  --weights /path/to/r3d_18-b3b3357e.pth --threads 1
python scripts/train_pilot.py pose data/pilot-split-v1.csv /path/to/clips /path/to/new-pose-run \
  --weights /path/to/pose_landmarker_lite.task --threads 1
python scripts/train_pilot.py majority data/pilot-split-v1.csv /path/to/clips /path/to/new-majority-run

python scripts/score_pilot.py data/pilot-split-v1.csv /path/to/new-video-run/predictions.csv
```

Each trainable model writes `predictions.csv`, `predictions-with-review.csv`, and a checkpoint for the trained layers. Reuse the original asset for the frozen feature extractor. Score either prediction CSV with the same scoring command.

## Expanded Paris training run

[Split v2](../data/pilot-split-v2.csv) adds 28 Paris attempts to the original 48. The additions comprise 26 men's 102 kg attempts, one women's 49 kg snatch and one women's 81 kg snatch. The new training pool contains 43 snatches and 33 clean and jerks. The 17 recently matched Rio attempts stay outside this experiment.

The run reused the original 100 clip files byte for byte and exported the 28 additions with the same audio removal and lower-third mask. Review of six frames per added clip found camera cuts, venue scoreboards, and platform lamps. The pose CNN consumes joint trajectories and visibility. Lighting, camera angles, and cuts can still affect which joints the tracker finds.

Retraining uses the same landmark extractor, CNN initialization seed, preprocessing, 40 epochs, and 0.60 review threshold. The larger pool gives each epoch more batches. The model fitted on 75 of 76 clips. Wesley Brian Kitts's second clean and jerk had usable hip and shoulder landmarks in 5 of 48 sampled frames and fell below the 50% training cutoff. Rio has already been scored, so these 52 attempts serve as a repeat benchmark. A new competition is needed for an independent evaluation of changes informed by Rio.

```sh
python scripts/prepare_pilot_clips.py data/pilot-split-v2.csv /path/to/new-clips \
  --paris-men /path/to/paris102.mp4 --rio /path/to/rio48.mp4 \
  --fetch-paris-women --reuse-v1-clips /path/to/original-clips
python scripts/train_pilot.py pose data/pilot-split-v2.csv /path/to/new-clips /path/to/new-pose-run \
  --weights /path/to/pose_landmarker_lite.task --threads 1
python scripts/score_pilot.py data/pilot-split-v1.csv /path/to/new-pose-run/predictions.csv
```

### Repeat benchmark results

| Metric | Original pose CNN | Expanded pose CNN |
| --- | ---: | ---: |
| Accuracy with a verdict on every attempt | 40/52 (76.9%) | 35/52 (67.3%) |
| Snatch | 19/21 | 19/21 |
| Clean and jerk | 21/31 | 16/31 |
| False passes among official no lifts | 3/25 | 16/25 |
| False rejects among official good lifts | 9/27 | 1/27 |
| False passes on annotated completed-looking no lifts | 2/4 | 4/4 |
| Accuracy on attempts decided under the review policy | 38/49 (77.6%) | 35/49 (71.4%) |
| Attempts deferred under the review policy | 3/52 | 3/52 |

The expanded model corrected eight prior errors and made thirteen new errors. The entire net drop came from clean and jerks. The expanded model called 27 of 31 clean and jerks good lifts, including 14 of the 17 official no lifts. The original model called six clean and jerks good lifts, including one official no lift. The review policy reduced the expanded model's overall false passes to 13 of 25.

The new data were concentrated in a single men's division. This repeat benchmark favors the original model for the pilot. A next experiment can add clean and jerk examples from more divisions and meets, with an emphasis on completed-looking no lifts, and evaluate on a fresh meet.

## Comparison with the same optimizer update budget

Each pool was trained with seeds 42, 43, and 44. Every run used 240 optimizer updates with eight clips per batch, the original architecture, and the same preprocessing and review threshold. The fixed-budget runs drop the incomplete final batch of each shuffled epoch. The original pool therefore uses 40 full epochs. The expanded pool uses 26 full epochs and six batches of the next epoch. The pose filter retained 48 and 75 clips respectively. Predicted verdicts and scores from seed 42 on the original pool matched the first pilot's CSVs byte for byte.

| Seed | Correct, original | Correct, expanded | False passes, original | False passes, expanded |
| --- | ---: | ---: | ---: | ---: |
| 42 | 40/52 | 41/52 | 3/25 | 9/25 |
| 43 | 38/52 | 42/52 | 3/25 | 8/25 |
| 44 | 35/52 | 36/52 | 2/25 | 5/25 |
| Mean across seeds | 72.4% | 76.3% | 10.7% | 29.3% |

With the fixed review policy, both pools averaged 36 correct verdicts out of 52. The original pool averaged 2.3 false passes and 3 deferrals per run. The expanded pool averaged 5.7 false passes and 7 deferrals. Counts with a verdict on every attempt include an average of 11.7 versus 5.0 false rejects per run. These three seeds describe training variation on the same clips. Rio remains a development benchmark, and [London 2012 is reserved for a separate evaluation](../data/london-holdout.md).

The expanded pool improved overall accuracy in every paired run and increased false passes in every paired run. At seed 42 its accuracy was 41/52 at 240 updates versus 35/52 in the earlier 40-epoch run. The batch handling also differs, so this comparison leaves the individual effects of training duration and batch handling unresolved. The original model remains the pilot reference for false passes.

```sh
python scripts/compare_pose_pools.py data/pilot-split-v1.csv data/pilot-split-v2.csv \
  /path/to/prepared-v2-clips /path/to/new-benchmark-run \
  --weights /path/to/pose_landmarker_lite.task --updates 240 --seeds 42 43 44
```
