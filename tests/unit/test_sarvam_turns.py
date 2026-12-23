import json

import httpx
import pytest

from nirantar.evals.sarvam_turns import evaluate
from nirantar.llm.gateway import LLMGateway, OpenAICompatibleProvider, StubProvider
from nirantar.voice.providers import SarvamSpeech, StubSpeech, VoiceUnavailable
from nirantar.voice.turn import CallSession
from nirantar.voice.understand import understand


@pytest.mark.parametrize("words", [
    "ఇది నా number కాదు.", "నా ఫోన్ నంబర్ కాదు", "यह मेरा number नहीं है।", "yeh mera number nahi hai",
])
def test_wrong_number_survives_model_outage(words):
    session = CallSession("te", "Test", "", StubSpeech([words]), strict_contact=True,
                          understand=lambda *_: pytest.fail("must not require a model"))
    result = session.turn(bytes(1600))
    assert result.intent == "wrong_person" and result.action == "mark_wrong_number"


@pytest.mark.parametrize("words", ["ఇది నా number కాదు?", "ఇది నా number కాదు అని చెప్పలేదు", "ये मेरा नंबर है"])
def test_ambiguous_number_not_marked_wrong(words):
    result = CallSession("te", "Test", "", StubSpeech([words]), strict_contact=True).turn(bytes(1600))
    assert result.intent == "contact_review"


@pytest.mark.parametrize("data", [None, [], {"transcript": 42}, {"audios": ["bad-data"]}, {"audios": []}])
def test_malformed_sarvam_responses(data):
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=data))) as client:
        provider = SarvamSpeech("fixture", client=client)
        with pytest.raises(VoiceUnavailable):
            provider.stt(b"xx", 8000, "te")
        with pytest.raises(VoiceUnavailable):
            provider.tts("test", "te")


@pytest.mark.parametrize("words,expected,action", [
    ("I will pay tomorrow", "promise_to_pay", "end_call"),
    ("Send me the payment link", "link_requested", "send_link"),
    ("అవును, లింక్ పంపండి", "link_requested", "send_link"),
    ("हाँ, लिंक भेज दो", "link_requested", "send_link"),
    ("I will pay tomorrow, send me the link", "promise_to_pay", "send_link"),
    ("Yes send it", "contact_review", "end_call"),
    ("Maybe send me the link", "contact_review", "end_call"),
    ("Don't send a link", "contact_review", "end_call"),
])
def test_contact_authority(words, expected, action):
    session = CallSession("en", "Test", "", StubSpeech([words]), strict_contact=True)
    result = session.turn(bytes(1600))
    assert (result.intent, result.action) == (expected, action)
    assert "sent" not in result.reply_text


def test_voice_does_not_fall_back_to_another_vendor():
    calls = []

    def fail(messages):
        calls.append(messages)
        return "invalid"

    llm = LLMGateway({"sarvam": StubProvider(fail), "groq": StubProvider(lambda _: pytest.fail())},
                     routes={"voice": [("groq", "x"), ("sarvam", "a"), ("sarvam", "b")]})
    assert understand("unsure", "en", llm, "other", tier="voice") == ("other", None, "rules")
    assert len(calls) == 1


def test_voice_v2_http_contract(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "fixture")
    monkeypatch.setenv("NIRANTAR_ENV", "test")
    gateway = LLMGateway.from_env()
    provider = gateway.providers["sarvam"]
    assert isinstance(provider, OpenAICompatibleProvider)

    def send(request):
        assert str(request.url) == "https://api.sarvam.ai/v2/chat/completions"
        assert request.headers["api-subscription-key"] == "fixture"
        assert request.extensions["timeout"]["read"] <= 4
        assert json.loads(request.content)["model"] == "sarvam-105b-conversations"
        data = json.dumps({"intent": "already_paid", "confidence": 0.9})
        return httpx.Response(200, json={"choices": [{"message": {"content": data}}]})

    with httpx.Client(transport=httpx.MockTransport(send)) as client:
        provider._client = client
        speech = StubSpeech(["the transfer went through", "stop calling", "wrong number"])
        report = evaluate(speech, gateway)
    assert report["passed"]
    assert [r["model_calls"] for r in report["rows"]] == [1, 0, 0]
    assert "transfer went through" not in json.dumps(report)
