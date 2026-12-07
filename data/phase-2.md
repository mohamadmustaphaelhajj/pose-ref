# Phase 2 dataset and evaluation

The session manifests use the official IWF attempt results. The Paris import covers Group A across all 10 divisions. It adds rows that were absent from the two Paris pilot manifests and checks the official weights and verdicts against the existing rows. The committed replay URLs identify the exact file to use when recording offsets. [IWF results](https://iwf.sport/results/results-by-events/results-by-events-2018-2025/?event_id=604) · [Replay collection metadata](https://archive.org/metadata/weightlifting-paris-olympics-2024)

The Olympic verdict index transforms Yuichi Abe's CC BY 4.0 workbook into a CSV of candidate matches. Each row points back to its sheet and row in the source. A blank `reconstructed_confidence` field indicates that no confidence phrase was extracted. Use the source notes from the workbook when evaluating those rows. The index covers medalists, includes some of the same Paris attempts, and carries no footage rights. [Abe workbook](https://doi.org/10.5281/zenodo.21047602) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Current coverage

| Lift | Official IWF results | Matched to replay | Matched and cleared for training |
| --- | ---: | ---: | ---: |
| Snatch | 427 | 47 | 0 |
| Clean and jerk | 379 | 53 | 0 |
| Total | 806 | 100 | 0 |

The Paris expansion includes 11 newly matched attempts from the men's 102 kg session. Their intervals were reviewed with one-second frame samples and checked by decoding the referenced video. The broadcast cues in these new intervals still need review. The [Rio source audit](rio-source-audit.md) adds 69 official results and 52 replay matches from a second meet. The Olympic verdict index is outside the counts above.

## Validate and count attempts

```sh
python scripts/dataset.py report data/manama-2024-m61a.csv data/paris-2024-*.csv data/rio-2016-w48a.csv
```

Use the official manifest for clip matching. For each verified interval, record the replay URL, offsets, visibility notes, and `video_status=matched`. When a source has documented permission for the intended model use, record `footage_reuse=training_allowed` and add a `training_permission_ref` column with the license or permission record. A pending or unverified entry remains available for discovery. Keep the scoreboard, referee decision lights, and commentary out of model inputs. Check camera cuts and preserve the down signal when it provides evidence about the lift.

The [draft footage request](footage-permission-request.md) identifies an IOC contact route and the proposed usage to clear before using the Olympic broadcasts for modeling.

## Freeze an evaluation split

Choose distinct validation and test meets when enough cleared clips are available. Use canonical athlete IDs across all meets, including aliases or country changes. The IWF manifests use IWF athlete IDs. The workbook index can contribute clips after matching to those identities.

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
