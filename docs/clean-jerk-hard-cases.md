# Hard clean-and-jerk attempts

The manifest pairs 31 official no lifts with 29 distinct official good lifts from seven sessions at Paris 2024, Rio 2016, and London 2012. Two good lifts each serve as the control for two attempts. Fifteen pairs use the same athlete. The other pairs use athletes from the same division, group, and broadcast session. Each pair has a similar camera angle at the jerk and finish. [Pair manifest](../data/clean-jerk-hard-cases-v1.csv)

| Role | Meet | Completed-looking no lifts | Unsettled finishes | Distinct good lifts |
| --- | --- | ---: | ---: | ---: |
| Training | Paris 2024 | 6 | 5 | 10 |
| Development | Rio 2016 | 3 | 7 | 9 |
| Repeat evaluation | London 2012 | 0 | 10 | 10 |
| Total | | 9 | 22 | 29 |

## Selection and labels

The source manifests contained 78 official no lifts. A frame-strip review screened every no lift across the full clip, with denser sampling around the overhead position for potential cases. Candidate controls were checked around the jerk and finish. Selection starts with the visible action and compares each selected no lift with a good lift. Matching favors the same athlete where the view is comparable and otherwise uses a nearby weight in the same session.

- A `completed_looking` attempt shows a visually plausible upright overhead hold and subsequent lowering. The category describes the footage and does not identify a rule violation.
- An `unsettled_finish` attempt reaches overhead during the jerk and then lowers or drops the bar before a clearly settled finish. This includes briefly received jerks as well as longer holds that stay in the split.

The IWF results supply the verdicts. The case notes describe visible movement. The focus interval is in seconds relative to the start of the case clip, and is a window for reviewing the jerk and finish. It is approximate and should be refined for any frame-level labels. The finish view describes the shot around the jerk. Other parts of a clip can include camera cuts or graphics. [Paris training](../data/clean-jerk-train-v2.csv) · [Rio development](../data/clean-jerk-rio-v1.csv) · [London repeat](../data/clean-jerk-london-v1.csv) · [London men's 94 kg repeat](../data/clean-jerk-london-m94-v1.csv)

## Baseline on the paired cases

On the three completed-looking Rio no lifts, the existing expanded overhead-control model passed two and deferred one. It rejected all seven Rio no lifts in the unsettled-finish group. With the Rio cutoff applied to London, it rejected six and deferred four of the ten unsettled finishes. London contributes no completed-looking no lifts to this batch. The selected clips come from previously used meets, and these counts describe the selected cases. An evaluation of completed-looking no lifts still needs footage from a separate meet. [Overhead-control benchmark](overhead-control.md)

## Validate

```sh
python scripts/validate_hard_cases.py
```

The validator joins both clips in each pair to their source manifests, checks verdicts and roles, confirms the case interval is within the clip, and reports the number of unique clips and reused controls. Count each control once when scoring the dataset. The repository contains clip references and annotations.
