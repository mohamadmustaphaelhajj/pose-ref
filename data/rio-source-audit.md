# Rio 2016 women's 48 kg source audit

The manifest records 69 official Group A attempts from 12 athletes. The IWF results show 36 snatches (19 good lifts and 17 no lifts) and 33 clean and jerks (14 good lifts and 19 no lifts). IWF athlete IDs stay intact for comparisons across meets. [Official IWF results](https://iwf.sport/results/results-by-events/results-by-events-upto2018/?event_id=362)

Fifty-two rows have approximate replay intervals. They cover 21 snatches and 31 clean and jerks, with both official outcomes represented. The second matching pass added 39 intervals by finding the decision graphics and reviewing the preceding footage. The matches use the athlete, lift, attempt number, and weight visible in the broadcast. One-second frame samples locate setup and bar return. Times refer to the 8,726.75-second 640 × 360 MP4 named `Rio.Olympics.2016.08.06.Weightlifting.Womens.48kg.Group.A.720p.NBC.WEBRip.AAC2.0.H.264-BTW.mp4`, with SHA-1 `2d04882155b162c3d2bc3da3816e4a01a8240422`. [Replay collection](https://archive.org/details/2016_Rio_Olympics_Weightlifting) · [Rio manifest](rio-2016-w48a.csv)

A third pass matched the other 17 attempts, bringing the manifest to all 69 official attempts. The additions cover 15 snatches and two clean and jerks. The review used the broadcast's athlete introductions and attempt graphics to distinguish repeated weights, then used one-second samples to place the setup and bar-return boundaries. FFmpeg decoded each interval. These timestamps are approximate, and the new clips still need a cue review before model use. The frozen 52-attempt Rio test split uses the first two passes.

The Rio replay uses a different broadcast layout from Paris. Attempt graphics sit on the lower left of the frame, and in some intervals the broadcast cuts tight during the rack position or bar return. The current clips need an overlay and audio review before model use. The item metadata lists no reuse license. Rio is a candidate for a meet holdout once footage permissions and clip coverage support one. [Archive metadata](https://archive.org/metadata/2016_Rio_Olympics_Weightlifting)

The montage review identified completed-looking no lifts, including Vuong Thi Huyen's first 83 kg snatch and Chen Wei-Ling's first 99 kg clean and jerk. Each broadcast graphic shows two white lights and one red light, while the IWF result lists a no lift. Use the official outcome as the label and flag the broadcast graphics as possible leakage. Milestones such as reaching an overhead hold are visual observations. The reason for the official decision remains unverified.

## Locate and inspect more attempts

The Rio locator samples the broadcast at two frames per second and proposes windows where the decision graphic appears. It uses the layout of the 640 × 360 replay above. It can also pick up lookalike colors, repeat detections, or miss attempts when the overlay is absent. Use the candidates to seek to the preceding action and confirm the athlete, weight, and attempt against the results. The locator requires NumPy and Pillow. The contact sheet tool requires Pillow. Both use FFmpeg.

```sh
python scripts/locate_rio_attempts.py /path/to/rio.mp4 /path/to/local-candidates
python scripts/replay_sheets.py /path/to/rio.mp4 /path/to/local-sheets \
  --window 5379 5395 --step 0.5
```

Repeat `--window` to review more intervals in one run. Use `--crop WIDTH HEIGHT X Y` for a closer look at an overlay. Sheet captions are approximate replay positions.

To reproduce the initial result rows, save the IWF page and run the importer. The committed manifest adds the video observations.

```sh
python scripts/import_rio.py /path/to/rio-results.html /path/to/new-rio.csv
```
