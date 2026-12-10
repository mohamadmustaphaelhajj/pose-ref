# Olympic Weightlifting Judge

This project aims to predict the official verdict on a video of a snatch or clean and jerk. The eventual app will return **good lift**, **no lift**, or **needs review** when footage is incomplete or the prediction is uncertain.

## Phase 1 — Source audit

Use official attempt results and full-session footage to assemble 30–50 reviewed attempts across the two lifts. Include obvious misses and completed-looking no lifts. Record whether the camera shows the athlete, barbell, finish, down signal, and bar return where applicable. Flag visible referee lights and verdict graphics, and record the footage reuse status.

Attempt labels come from the official results. Video observations are recorded separately. See [the dataset schema](data/README.md).

See the [Manama 2024 source audit](data/source-audit.md) and its [candidate attempt manifest](data/manama-2024-m61a.csv).

The [Paris 2024 footage audit](data/paris-source-audit.md) adds 32 matched attempts across both lifts.

## Phase 2 — Dataset and evaluation

The [dataset workflow](data/phase-2.md) covers the expanded Paris results, Olympic verdict index, manifest validation, and evaluation splits by meet and athlete.

## Phase 3 — Pilot models

The [Paris-to-Rio pilot](docs/pilot-models.md) compares a fine-tuned video classifier and a custom temporal CNN over joint trajectories on the same frozen split.

## Phase 4 — Clean-and-jerk evidence

The [clean-and-jerk benchmark](docs/clean-jerk-evidence.md) compares joint, lift-phase, and barbell features at matched review coverage on Rio and London.

The [overhead-control benchmark](docs/overhead-control.md) tests a smaller model built from wrist height, time overhead, and projected arm extension.

The [hard-case dataset](docs/clean-jerk-hard-cases.md) pairs official no lifts that reached overhead with comparable good lifts.

The [dense jerk tracking benchmark](docs/dense-jerk-tracking.md) tests elbow and bar motion and evaluates the existing overhead model on a small reserved Tokyo session sample.

The [fresh hard-case evaluation](docs/fresh-hard-case-evaluation.md) records replay checks and scores audited case/control pairs with the fixed Rio cutoff.
