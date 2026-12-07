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
