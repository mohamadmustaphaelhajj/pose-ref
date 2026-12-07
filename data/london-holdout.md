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
