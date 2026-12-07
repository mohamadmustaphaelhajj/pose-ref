# Sources for expanding the lift dataset

Phase 1 reached the original target with 32 replay intervals matched to Paris 2024 official results. Official competition verdicts supply the classification labels. An optional independent review can measure whether a referee can reproduce the verdict from the footage. Camera coverage and footage permissions are recorded separately from the outcome.

## Olympic attempt labels

Yuichi Abe's *Olympic Weightlifting Attempt-Level GL/NL Dataset, 2000–2024* is published under CC BY 4.0. The workbook contains 1,755 verdicts across seven Olympic Games, including 1,240 good lifts and 515 no lifts. It represents competition-day medalists and includes both women's and men's divisions. The 27 other rows contain no verdict. [Zenodo workbook and license](https://doi.org/10.5281/zenodo.21047602)

The workbook supplies names, attempt numbers, weights, and provenance. It contains no clips or replay timestamps. Some historical verdicts are reconstructed and flagged in the source notes. Verify the final evaluation labels against primary competition records. Medalists alone are a selected sample, so collect other placements when matching sessions.

## Clean-and-jerk footage with an explicit reuse license

Samarasekera et al.'s *MM-CleanJerk* is published under CC BY 4.0. It documents front and side video for 28 of 54 recording sets. The full dataset consists of 246 clean-and-jerk repetitions from 19 athletes with movement phase annotations. Its documented labels provide clean and jerk phase boundaries. No official competition verdict field is listed. This footage can support movement tracking or phase segmentation. [Zenodo dataset and license](https://doi.org/10.5281/zenodo.24676946)

## Competition footage

The Internet Archive Paris replay collection offers women's and men's sessions. The item metadata does not specify a footage license. Use source references and timestamps in the audit while training and redistribution permissions are investigated. The CC BY license on Abe's workbook applies to the workbook. [Replay metadata](https://archive.org/metadata/weightlifting-paris-olympics-2024)

### Paris women's 59 kg session

The women's 59 kg Group A manifest contains 71 official attempts across 12 athletes. It covers 36 snatches (23 good lifts and 13 no lifts) and 35 clean and jerks (17 good lifts and 18 no lifts). One empty attempt slot was excluded. All 18 medalist entries in the CC BY workbook matched the corresponding IWF attempt numbers, weights, and outcomes. [Official IWF results](https://iwf.sport/results/results-by-events/results-by-events-2018-2025/?event_id=604) · [Women's 59 kg manifest](paris-2024-w59a.csv)

The manifest identifies the matching session replay. The first pass matched five attempts, including two of Yenny Fernanda Alvarez Caicedo's completed-looking clean-and-jerk no lifts. The targeted pass added nine clean and jerks, including six official no lifts and three good lifts. It matched the live views against the athlete, attempt number, and weight, distinguished subsequent replays, and checked the decoded action around the boundaries. The added no lifts include failures in the clean and in the jerk. They still need a verdict-cue review before model use.

### Paris women's 81 kg clean and jerks

Four additional clean and jerks were matched and decoded in this division, including three official no lifts. Kim Suhyeon's second attempt at 147 kg is a completed-looking official no lift. The footage shows a standing overhead hold and bar return, followed by three white lights in the broadcast graphic. The official IWF record supplies the label. The footage review leaves rule attribution open. [Paris candidates manifest](paris-2024-candidates.csv)

## Independent evaluation replay

The [London holdout inventory](london-holdout.md) reserves the women's 75 kg and men's 77 kg Group A sessions for evaluation. These sessions have viewable replays and official attempt results.
