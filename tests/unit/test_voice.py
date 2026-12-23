from __future__ import annotations

import array
import base64
import json
import math

import pytest
from fastapi.testclient import TestClient

from nirantar.voice.audio import EXOTEL_ALIGN, EXOTEL_MIN_CHUNK, EndOfUtterance, exotel_chunks
from nirantar.voice.gateway import CallRecord, build_app
from nirantar.voice.providers import StubSpeech
from nirantar.voice.turn import CallSession, intent_of, redact_secrets

RATE = 8000


@pytest.mark.parametrize("outage", [True, False])
def test_failed_recognition_or_duplicate_finish_never_sends(outage):
    from nirantar.voice.providers import VoiceUnavailable

    def recognize(_):
        if outage:
            raise VoiceUnavailable("test outage")
        return "send me a link"

    outcomes = []

    def finish(ctx, record, outcome):
        outcomes.append(outcome)
        return False  # another session already committed its result

    app = build_app(lambda: StubSpeech(recognize), lambda *_: pytest.fail("duplicate action"),
                    context_for=lambda _: {"language": "en", "merchant": "Test", "amount_text": ""},
                    on_finish=finish)
    with TestClient(app).websocket_connect("/voice/exotel") as ws:
        ws.send_json({"event": "start", "start": {"stream_sid": "s", "call_sid": "c"}})
        while ws.receive_json()["event"] != "mark":
            pass
        data = base64.b64encode(tone(500) + silence(800)).decode()
        ws.send_json({"event": "media", "media": {"payload": data}})
        while (msg := ws.receive())["type"] != "websocket.close":
            pass
        assert msg["code"] == (1011 if outage else 1000)
    assert outcomes == ["contact_review" if outage else "link_requested"]


@pytest.mark.parametrize("lang", ["hi", "te", "en"])
def test_unverified_listener_never_hears_account_details(lang):
    from nirantar.voice.providers import VoiceUnavailable

    session = CallSession(lang, "Merchant", "98765", StubSpeech(["how much"]), strict_contact=True,
                          plan="private_plan", due_text="private_date")
    for message in (session.greeting()[0], session.turn(tone(300)).reply_text):
        assert all(field not in message for field in ("98765", "private_plan", "private_date"))
    session.scripts = {"greeting": "Your amount is {amount}"}
    with pytest.raises(VoiceUnavailable):
        session.greeting()


@pytest.mark.parametrize("stop", ["never ring me again", "कॉल ना करें", "కాల్ చేయకు", "please call చెయ్యొద్దు"])
def test_partial_stop_survives_contradictory_final(stop):
    from nirantar.voice.realtime import read_turn

    events = [{"event": "transcript.partial", "text": stop},
              {"event": "transcript.final", "text": "call me later"}]
    assert read_turn(events) == (stop, False)
    assert intent_of(stop) == "opt_out"


def test_interim_uncertainty_cannot_become_a_promise():
    from nirantar.voice.realtime import read_turn

    events = [{"event": "transcript.partial", "text": "please don't"},
              {"event": "transcript.final", "text": "I will pay tomorrow"}]
    assert read_turn(events)[1]
    assert read_turn(events[:1])[1]
    assert read_turn([{"event": "error"}])[1]
    assert read_turn([{"event": "transcript.final", "text": ""}])[1]


def test_sarvam_silence_and_private_errors():
    import httpx

    from nirantar.voice.providers import SarvamSpeech, VoiceUnavailable

    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(429, text="private provider content")

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        speech = SarvamSpeech("test", client)
        assert speech.stt(bytes(24000), RATE, "hi").text == "" and not requests
        for operation in (lambda: speech.stt(tone(500), RATE, "hi"), lambda: speech.tts("test", "hi"),
                          lambda: speech.transcribe_file(b"test", "audio/ogg"), lambda: speech.tts_file("test", "hi")):
            with pytest.raises(VoiceUnavailable, match="HTTP 429") as error:
                operation()
            assert "private" not in str(error.value)


def tone(ms: int, amp: int = 6000) -> bytes:
    n = RATE * ms // 1000
    return array.array("h", (int(amp * math.sin(2 * math.pi * 440 * i / RATE)) for i in range(n))).tobytes()


def silence(ms: int) -> bytes:
    return b"\x00\x00" * (RATE * ms // 1000)


def test_exotel_chunks_are_protocol_compliant() -> None:
    chunks = exotel_chunks(tone(1234))
    assert all(len(c) >= EXOTEL_MIN_CHUNK and len(c) % EXOTEL_ALIGN == 0 for c in chunks)
    with pytest.raises(ValueError):
        exotel_chunks(b"x", chunk=1000)


def test_end_of_utterance_detection() -> None:
    vad = EndOfUtterance(RATE)
    assert vad.feed(silence(500)) is None                   # silence alone is not speech
    assert vad.feed(tone(400)) is None                      # speaking
    utt = vad.feed(silence(700))                            # ≥600 ms quiet ends the utterance
    assert utt is not None and len(utt) >= len(tone(400))
    assert vad.feed(tone(60) + silence(700)) is None        # too short to be speech (a click)


@pytest.mark.parametrize(("text", "intent"), [
    ("haan, link bhejo", "promise_to_pay"), ("అవును, లింక్ పంపండి", "promise_to_pay"),
    ("मैंने नौकरी चली गई है", "hardship"), ("I lost my job last month", "hardship"),
    ("please don't call me again", "opt_out"), ("what?", "other"),
])
def test_intents_across_languages(text: str, intent: str) -> None:
    assert intent_of(text) == intent


def test_otp_is_redacted_and_never_stored() -> None:
    clean, secret = redact_secrets("my OTP is 4 5 6 7 8 9")
    assert secret and "4 5 6" not in clean and "[REDACTED]" in clean
    session = CallSession("en", "Chai Club", "₹999", StubSpeech(["my OTP is 482913"]))
    r = session.turn(tone(500))
    assert r.intent == "otp_guard" and r.action == "none" and "482913" not in session.transcript_log[0]
    assert "never" in r.reply_text.lower()


def test_hardship_transfers_to_human_and_reprompt_then_end() -> None:
    s = CallSession("te", "Chai Club", "₹999", StubSpeech(["ఉద్యోగం పోయింది"]))
    assert s.turn(tone(500)).action == "transfer_to_human" and s.ended
    s2 = CallSession("en", "Chai Club", "₹999", StubSpeech(["hmm", "what"]))
    assert s2.turn(tone(500)).reply_key == "reprompt"
    assert s2.turn(tone(500)).action == "end_call"


def _exotel_call(client: TestClient, transcripts: list[str], language: str = "te") -> list[dict]:
    received = []
    with client.websocket_connect("/voice/exotel") as ws:
        ws.send_text(json.dumps({"event": "connected"}))
        ws.send_text(json.dumps({"event": "start", "start": {
            "stream_sid": "st_1", "call_sid": "call_1",
            "custom_parameters": {"language": language, "merchant": "Chai Club", "amount_text": "₹999"}}}))
        # greeting audio comes back first
        while True:
            m = json.loads(ws.receive_text())
            received.append(m)
            if m["event"] == "mark":
                break
        speech = tone(500) + silence(800)
        for i in range(0, len(speech), 3200):
            ws.send_text(json.dumps({"event": "media", "media": {
                "payload": base64.b64encode(speech[i:i + 3200]).decode()}}))
        while True:
            m = json.loads(ws.receive_text())
            received.append(m)
            if m["event"] == "stop":
                break
    return received


def test_exotel_stream_end_to_end_with_stub_speech() -> None:
    records: dict[str, CallRecord] = {}
    actions: list[tuple[str, str]] = []
    stub = StubSpeech(["అవును, లింక్ పంపండి"])
    app = build_app(lambda: stub, lambda ctx, action: actions.append((ctx["call_sid"], action)), records)
    msgs = _exotel_call(TestClient(app), ["అవును"])
    media = [base64.b64decode(m["media"]["payload"]) for m in msgs if m["event"] == "media"]
    assert media and all(len(p) % 320 == 0 and len(p) >= 3200 for p in media)
    assert actions == [("call_1", "send_link")]
    rec = records["call_1"]
    assert rec.turns[0]["role"] == "agent" and "రికార్డ్" in rec.turns[0]["text"]     # recording disclosure first
    assert rec.turns[1]["intent"] == "promise_to_pay"
    assert rec.barge_ins >= 1                              # we spoke straight over the greeting in this test


def test_line_silence_never_cuts_the_greeting_off() -> None:
    """A phone line streams audio all call long. Silence (or a breath) while the agent talks is not a barge-in —
    found when every greeting was cut off two seconds in on the softphone."""
    records: dict[str, CallRecord] = {}
    app = build_app(lambda: StubSpeech([]), lambda ctx, action: None, records)
    with TestClient(app).websocket_connect("/voice/exotel") as ws:
        ws.send_text(json.dumps({"event": "start", "start": {
            "stream_sid": "st_1", "call_sid": "call_q", "custom_parameters": {"language": "en"}}}))
        while json.loads(ws.receive_text())["event"] != "mark":
            pass
        quiet = silence(1000)
        for i in range(0, len(quiet), 3200):
            ws.send_text(json.dumps({"event": "media", "media": {"payload": base64.b64encode(
                quiet[i:i + 3200]).decode()}}))
        ws.send_text(json.dumps({"event": "stop"}))
    assert records["call_q"].barge_ins == 0


@pytest.mark.parametrize("speech", [tone(450), tone(80) + silence(800), tone(500) + silence(700) + tone(400)],
                         ids=["cut-off", "short", "second-utterance"])
def test_interrupted_audio_blocks_action(speech):
    outcomes = []
    app = build_app(lambda: StubSpeech(["send link"]), lambda *_: pytest.fail("unsafe contact"),
                    context_for=lambda _: {"language": "hi", "merchant": "Test", "amount_text": ""},
                    on_finish=lambda _, record, outcome: outcomes.append(outcome))
    with TestClient(app).websocket_connect("/voice/exotel") as ws:
        ws.send_json({"event": "start", "start": {"stream_sid": "s", "call_sid": "c"}})
        while ws.receive_json()["event"] != "mark":
            pass
        ws.send_json({"event": "media", "media": {"payload": base64.b64encode(speech).decode()}})
        ws.send_json({"event": "stop"})
        while ws.receive()["type"] != "websocket.close":
            pass
    assert outcomes == ["contact_review"]


@pytest.mark.parametrize("words", ["मुझे कॉल", "నాకు కాల్", "please don’t", "call नहीं", "don't stop calling"])
def test_unclear_contact_never_reaches_model(words):
    session = CallSession("hi", "Test", "", StubSpeech([words]), strict_contact=True,
                          understand=lambda *_: pytest.fail("ambiguous request routed to model"))
    result = session.turn(tone(300))
    assert result.intent == "contact_review" and result.action == "end_call"


@pytest.mark.parametrize("prediction", ["callback_later", "promise_to_pay"])
def test_model_alone_cannot_authorise_contact(prediction):
    session = CallSession("en", "Test", "", StubSpeech(["uh maybe"]), strict_contact=True,
                          understand=lambda *_: (prediction, "tomorrow", "model"))
    result = session.turn(tone(300))
    assert result.intent == "contact_review" and result.action == "end_call"
    assert session.ended


def test_contact_metrics_separate_recognition_from_hold():
    from nirantar.evals.contact_safety import metrics

    rows = [{"stop": a, "decision": b} for a, b in [(True, True), (True, False), (False, True), (False, False)]]
    summary = metrics(rows, "decision")
    assert summary["recall"] == summary["precision"] == summary["false_negative_rate"] == 0.5
