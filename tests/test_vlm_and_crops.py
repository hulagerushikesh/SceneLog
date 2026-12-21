from PIL import Image

from scenelog.crops import crop_box, shrink
from scenelog.vlm import PROMPT, QUESTIONS, parse_reply


def test_reply_on_two_lines():
    assert parse_reply("YES\nA white van stops by the kerb.") == (True, "A white van stops by the kerb.")


def test_reply_on_one_line_and_odd_punctuation():
    assert parse_reply("**No.** The red car keeps driving.") == (False, "The red car keeps driving.")
    assert parse_reply("Yes, a man climbs into a grey SUV") == (True, "a man climbs into a grey SUV")


def test_reply_without_yes_or_no_counts_as_no_verdict():
    assert parse_reply("Maybe.\nHard to tell.")[0] is None
    assert parse_reply("") == (None, "")


def test_prompt_matches_the_frozen_wording():
    text = PROMPT.format(question=QUESTIONS["vehicle_stops"])
    assert text.startswith("These are 3 frames from a fixed outdoor camera, 2 seconds apart")
    assert "Does the vehicle in the middle of the picture come to a stop?" in text
    assert text.endswith("in at most 15 words.")
    assert set(QUESTIONS) == {"vehicle_stops", "vehicle_starts",
                              "person_enters_vehicle", "person_exits_vehicle"}


def test_crop_grows_by_half_and_stays_in_frame():
    assert crop_box((100, 100, 200, 150), (1920, 1080)) == (50, 75, 250, 175)
    assert crop_box((0, 0, 100, 100), (1920, 1080)) == (0, 0, 150, 150)
    # A person box widens the crop to hold both.
    assert crop_box((100, 100, 200, 150), (1920, 1080), extra=(190, 80, 230, 170)) == (35, 35, 295, 215)


def test_shrink_caps_longest_side():
    assert shrink(Image.new("RGB", (896, 300))).size == (448, 150)
    assert shrink(Image.new("RGB", (200, 100))).size == (200, 100)


def test_describe_first_reply_takes_the_last_yes_or_no():
    from scenelog.vlm import parse_reply_last

    text = "A grey sedan is parked. A man walks to it and opens the door.\nYES"
    assert parse_reply_last(text) == (True, "A grey sedan is parked. A man walks to it and opens the door.")
    assert parse_reply_last("A white van drives past.\nAnswer: NO") == (False, "A white van drives past.")
    assert parse_reply_last("No person is visible near the car.")[0] is None
    assert parse_reply_last("A car parks.\n**No.**") == (False, "A car parks.")
    assert parse_reply_last("A red car stands still.") == (None, "A red car stands still.")


def test_variants_change_only_frames_and_order():
    from scenelog.vlm import VARIANTS

    a, b, c, d = (VARIANTS[k] for k in "ABCD")
    assert a.text("vehicle_stops") == PROMPT.format(question=QUESTIONS["vehicle_stops"])
    assert c.text("vehicle_stops") == a.text("vehicle_stops").replace("3 frames", "5 frames")
    assert d.text("vehicle_starts") == b.text("vehicle_starts").replace("3 frames", "5 frames")
    assert b.text("person_exits_vehicle").endswith(
        "with only YES or NO: Does a person get out of the vehicle in the middle of the picture?")
    assert len(a.offsets_s) == len(b.offsets_s) == 3 and len(c.offsets_s) == len(d.offsets_s) == 5
