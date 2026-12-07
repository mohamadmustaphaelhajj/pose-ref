# Dataset schema

Each row represents one competition attempt. Identify it by meet, division, group, athlete ID, lift type, and attempt number (1–3). Record the attempted weight in kg, the official verdict (`good_lift` or `no_lift`), and the official results URL.

A video match requires the same athlete, lift, attempt number, and loaded weight, checked against the full-session footage. Store the video URL and start/end offsets in seconds. Include the setup and follow the attempt through the bar return or early termination. Record missing evidence explicitly. A matched clip must have a positive duration.

Record camera view, obstructions, down signal, bar return, verdict cues, and whether a reviewer can make the call from the clip. Record failure phase only if visible and a rule violation only if supported by evidence. Keep footage reuse status separate from the official verdict. Publish clip references first and include downloadable media only where redistribution is permitted.
