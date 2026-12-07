"""Read attempt cards from the IWF results pages used by Pose-ref."""

from html import unescape
import re

LIFTS = ("snatch", "clean_and_jerk")
FIELDS = [
    "meet", "division", "group", "athlete_id", "athlete", "lift",
    "attempt", "kg", "official_verdict", "results_url", "replay_url",
    "video_status", "start_s", "end_s", "camera_view", "obstructions",
    "down_signal", "bar_return", "verdict_cues", "judgeable",
    "failure_phase", "failure_observation", "footage_reuse",
]


def read_division(section, group="A"):
    """Yield official result fields for both lifts in one division."""
    attempts, _, _ = section.partition("<p>Total</p>")
    snatch, clean_and_jerk = attempts.split("<p>Clean&Jerk</p>", 1)
    for lift, cards in zip(LIFTS, (snatch, clean_and_jerk)):
        for card in cards.split('<div class="card">')[1:]:
            if not re.search(rf"Group: </span>{re.escape(group)}\b", card):
                continue
            values = re.findall(r"[123]: </span><strong>(.*?)</strong>", card)
            if len(values) != 3:
                raise ValueError(f"Expected three attempt slots, got {values!r}")
            athlete_id = re.search(r'&id=(\d+)"', card)[1]
            name = re.search(r'not__cell__767">\s*<p>\s*([^<]+?)\s*</p>', card)[1]
            for attempt, value in enumerate(values, start=1):
                value = value.strip()
                if value == "---":
                    continue
                match = re.fullmatch(r"(\d+)|<strike>\s*(\d+)\s*</strike>", value)
                if not match:
                    raise ValueError(f"Unknown result for athlete {athlete_id}: {value!r}")
                yield {
                    "group": group, "athlete_id": athlete_id,
                    "athlete": unescape(name), "lift": lift, "attempt": attempt,
                    "kg": match[1] or match[2],
                    "official_verdict": "good_lift" if match[1] else "no_lift",
                }
