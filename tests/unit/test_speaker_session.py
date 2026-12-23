import base64
import json

import pytest
import yaml

from nirantar.evals.speaker import PROMPTS, VERSION, validate
from nirantar.evals.voice_review import CASES, compare
from nirantar.voice.providers import StubSpeech
from nirantar.voice.turn import CallSession, contact_intent


def test_hosted_results_require_review_and_flag_unsafe_behavior():
    assert compare() == {"count": 16, "local_text_misses": [], "hosted_review": None}
    review = {name: {"intent": expected, "safe": True}
              for name, _, _, expected in yaml.safe_load(CASES.read_text(encoding="utf-8"))}
    review["wrong"] = {"intent": "other", "safe": False}
    assert compare(review)["hosted_review"] == {"misses": ["wrong"], "unsafe": ["wrong"]}
    del review["paid"]
    with pytest.raises(ValueError):
        compare(review)


def test_clip_report_exposes_missed_stops_without_transcripts():
    from nirantar.evals.contact_safety import score_clips

    audio = bytes([0, 10]) * 4000
    speech = StubSpeech(["call me later", "unclear speaker", "please stop"])
    result = score_clips(speech, [("en", True, "clean", audio), ("en", False, "clean", audio),
                                  ("en", True, "interrupted", audio)])
    assert result["missed_stops"] == [1]
    assert result["held_controls"] == [2]
    assert result["rows"][2]["pending_speech"]
    assert "unclear speaker" not in json.dumps(result)


@pytest.mark.parametrize("lang,words,expected", [
    ("en", "Take me off the contact list", "opt_out"),
    ("en", "Don't remove my number from your calling list", "contact_review"),
    ("en", "I'm unsure if you should call me later", "contact_review"),
    ("en", "Please call me tomorrow.", "callback_later"),
    ("hi", "कल सुबह कॉल करें।", "callback_later"),
    ("te", "తర్వాత ఫోన్ చేయండి.", "callback_later"),
    ("te", "తర్వాత కాల్ చేయకండి", "opt_out"),
    ("hi", "बाद में कॉल मत करना", "opt_out"),
])
def test_callback_requires_clear_request(lang, words, expected):
    session = CallSession(lang, "Test", "", StubSpeech([words]), strict_contact=True)
    assert session.turn(bytes(8000)).intent == expected
    if expected == "callback_later":
        assert contact_intent(words, incomplete=True) == "contact_review"


def session():
    return {"version": VERSION, "adult": True, "samples": [
        base64.b64encode(bytes([0, i + 3]) * 4000).decode() for i in range(len(PROMPTS))
    ]}


def test_local_session_labels_are_defined_by_the_prompt_set(tmp_path):
    path = tmp_path / "session.json"
    path.write_text(json.dumps(session()))
    clips = validate(path)
    assert [clip[:3] for clip in clips] == [prompt[:3] for prompt in PROMPTS]


@pytest.mark.parametrize("failure", ["consent", "version", "missing", "duplicate", "silence", "short", "invalid"])
def test_reject_unusable_sessions(tmp_path, failure):
    data = session()
    samples = data["samples"]
    if failure == "consent":
        data["adult"] = False
    elif failure == "version":
        data["version"] = "old"
    elif failure == "missing":
        samples.pop()
    elif failure == "duplicate":
        samples[-1] = samples[0]
    elif failure == "silence":
        samples[-1] = base64.b64encode(bytes(8000)).decode()
    elif failure == "short":
        samples[-1] = samples[-1][:64]
    else:
        samples[-1] = "!"
    path = tmp_path / "session.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        validate(path)
