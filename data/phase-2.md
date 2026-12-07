# Phase 2 dataset and evaluation

The session manifests use the official IWF attempt results. The Paris import covers Group A across all 10 divisions. It adds rows that were absent from the two Paris pilot manifests and checks the official weights and verdicts against the existing rows. The committed replay URLs identify the exact file to use when recording offsets. [IWF results](https://iwf.sport/results/results-by-events/results-by-events-2018-2025/?event_id=604) · [Replay collection metadata](https://archive.org/metadata/weightlifting-paris-olympics-2024)

The Olympic verdict index transforms Yuichi Abe's CC BY 4.0 workbook into a CSV of candidate matches. Each row points back to its sheet and row in the source. A blank `reconstructed_confidence` field indicates that no confidence phrase was extracted. Use the source notes from the workbook when evaluating those rows. The index covers medalists, includes some of the same Paris attempts, and carries no footage rights. [Abe workbook](https://doi.org/10.5281/zenodo.21047602) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Current coverage

| Lift | Official IWF results | Matched to replay | Matched and cleared for training |
| --- | ---: | ---: | ---: |
| Snatch | 427 | 79 | 0 |
| Clean and jerk | 379 | 79 | 0 |
| Total | 806 | 158 | 0 |

The [Paris footage audit](paris-source-audit.md#additional-paris-matches) covers the completed men's 102 kg session and the first matches in the women's 49 kg and 81 kg sessions. The [Rio source audit](rio-source-audit.md) covers all 69 official attempts from the women's 48 kg session. The Olympic verdict index is outside the counts above.

The remaining 648 records comprise 590 Paris attempts across nine sessions and 58 Manama attempts. The Paris manifests identify the source file for each session, and all ten indexed Paris files returned HTTP byte ranges during the source check. The Manama replay listing presents a sign-in option. [Paris archive metadata](https://archive.org/metadata/weightlifting-paris-olympics-2024) · [Manama replay](https://weightliftinghouse.tv/programs/m-61-a-world-championships-2024-2c93bc)

## Validate and count attempts

```sh
python scripts/dataset.py report data/manama-2024-m61a.csv data/paris-2024-*.csv data/rio-2016-w48a.csv
```

Use the official manifest for clip matching. For each verified interval, record the replay URL, offsets, visibility notes, and `video_status=matched`. When a source has documented permission for the intended model use, record `footage_reuse=training_allowed` and add a `training_permission_ref` column with the license or permission record. A pending or unverified entry remains available for discovery. Keep the scoreboard, referee decision lights, and commentary out of model inputs. Check camera cuts and preserve the down signal when it provides evidence about the lift.

The [draft footage request](footage-permission-request.md) describes the IOC contact route and the proposed uses for a future rights enquiry.

## Freeze an evaluation split

For a three-way benchmark, choose distinct validation and test meets when enough cleared clips are available. Use canonical athlete IDs across all meets, including aliases or country changes. The IWF manifests use IWF athlete IDs. The workbook index can contribute clips after matching to those identities.

```sh
python scripts/dataset.py split data/manama-2024-m61a.csv data/paris-2024-*.csv data/rio-2016-w48a.csv \
  --validation-meet "Validation meet name" \
  --test-meet "Test meet name" \
  --output /path/to/split-v1.csv
```

Include new competition manifests in this command as they become available. Both holdout flags can be repeated. The split keeps each meet together and removes overlapping athletes from lower-priority cohorts in the order test, validation, then train. Review the reported exclusions and the counts by lift and verdict before freezing a split. The same frozen splits will be used for both models.

Report false passes among official no lifts, false rejects among official good lifts, and model abstentions. Show counts and rates by lift. Report completed-looking no lifts separately where footage annotations support that distinction. Use validation to set abstention thresholds and keep the test set for final comparison.

## Rebuild the source indexes

Save the IWF event HTML, Internet Archive metadata JSON, and Abe workbook using the source links above. The Olympic verdict importer requires `openpyxl`. The Paris importer produces fresh candidate rows. Video annotations added after import are stored in the committed manifest.

```sh
python scripts/import_paris.py /path/to/paris.html /path/to/archive.json /path/to/new-paris.csv \
  --pilot data/paris-2024-m102a.csv data/paris-2024-w59a.csv
python scripts/import_olympic_verdicts.py /path/to/source.xlsx /path/to/new-index.csv
```

## Frozen two-meet pilot

[Version 1](pilot-split-v1.csv) assigns all 48 matched Paris attempts to training and all 52 matched Rio attempts to test. The IWF athlete IDs do not overlap. This pilot uses the matched recordings with their footage status recorded as `unverified`. Use Paris alone for model development. Fix model and abstention settings before scoring Rio. If tuning is needed, group any internal Paris validation by athlete and refit on the full Paris cohort after choosing settings.

| Split | Snatch good / no lift | Clean and jerk good / no lift | Total |
| --- | ---: | ---: | ---: |
| Paris train | 13 / 13 | 10 / 12 | 48 |
| Rio test | 13 / 8 | 14 / 17 | 52 |

To reproduce the frozen split, run this command with the manifest revisions from commit `d102147`. Running it against current manifests would include later replay matches.

```sh
python scripts/dataset.py pilot-split data/paris-2024-*.csv data/rio-2016-w48a.csv \
  --train-meet "Paris 2024 Olympic Games" --test-meet "Rio 2016 Olympic Games" \
  --output /path/to/pilot-split-v1.csv
```

Generate local clips outside the public repository. The extractor checks the supplied local replay files against the audit fingerprints. Use `--paris-women` with the exact file or replace that argument with `--fetch-paris-women` to read the five intervals from the indexed replay. Output paths follow `train/<clip_id>.mp4` and `test/<clip_id>.mp4` in the chosen directory. The command requires Python 3.11 or newer and FFmpeg with libx264.

```sh
python scripts/prepare_pilot_clips.py data/pilot-split-v1.csv /path/to/local-pilot-clips \
  --paris-men /path/to/paris102.mp4 --paris-women /path/to/paris59.mp4 \
  --rio /path/to/rio48.mp4
```

The export removes audio and masks the main lower-third graphic in each broadcast. Arena scoreboards and other graphics can still reveal results. The clips need an additional review for those cues before judging accuracy is interpreted. Rio uses one women's division and Paris is mostly one men's division. The test measures transfer to this one meet and division.

Score a CSV with columns `clip_id,predicted_verdict` for all 52 Rio test clips. Valid predictions are `good_lift`, `no_lift`, and `needs_review`. Results include coverage, accuracy with and without abstentions in the denominator, false passes among no lifts, and false rejects among good lifts. The completed-looking breakdown uses only the examples flagged in the source notes.

```sh
python scripts/score_pilot.py data/pilot-split-v1.csv /path/to/rio-predictions.csv
```
