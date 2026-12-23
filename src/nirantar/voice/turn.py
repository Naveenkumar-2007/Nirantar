"""Voice turn engine: caller utterance → STT → safety screen → intent → scripted, compliant reply → TTS.

Replies are the tenant's approved scripts per language from the template registry (no free LLM speech on money
calls in v1). Safety rules:
- The agent never asks for OTPs/PINs. If the caller starts reading one out, it is redacted from the stored
  transcript and the caller is told never to share it.
- Hardship, distress or complaint → immediate transfer to a human.
- Recording disclosure is the first thing said on every call (ADR-0004 e).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import httpx
from sqlalchemy.engine import Connection

from nirantar.settings import templates
from nirantar.voice.providers import SpeechProvider, VoiceUnavailable

Action = Literal["none", "send_link", "transfer_to_human", "record_opt_out", "end_call", "verify_payment",
                 "open_dispute", "call_back_later", "mark_wrong_number"]

VOICE_KEYS = ("greeting", "promise_to_pay", "hardship", "opt_out", "otp_guard", "reprompt", "goodbye",
              "already_paid", "dispute", "explain", "callback_later", "wrong_person")
MAX_EXPLAINS = 2
# (text, language, keyword intent, business) → (intent, when, source); see voice/understand.py
Understand = Callable[[str, str, str, str], tuple[str, "str | None", str]]
# intent → (reply script, action, the call ends)
_OUTCOMES: dict[str, tuple[str, Action, bool]] = {
    "contact_review": ("goodbye", "end_call", True),
    "promise_to_pay": ("promise_to_pay", "send_link", True),
    "link_requested": ("goodbye", "send_link", True),
    "hardship": ("hardship", "transfer_to_human", True),
    "opt_out": ("opt_out", "record_opt_out", True),
    "already_paid": ("already_paid", "verify_payment", True),
    "dispute": ("dispute", "open_dispute", True),
    "callback_later": ("callback_later", "call_back_later", True),
    "wrong_person": ("wrong_person", "mark_wrong_number", True),
}


def platform_scripts(language: str) -> dict[str, str]:
    """Platform default scripts (settings/defaults/templates.yaml), English where a language has none."""
    out = {}
    for k in VOICE_KEYS:
        body = templates.platform_default(f"voice.{k}", language) or templates.platform_default(f"voice.{k}", "en")
        assert body is not None, f"missing platform voice script voice.{k}"
        out[k] = body
    return out


def tenant_scripts(conn: Connection, tenant_id: str, language: str) -> dict[str, str]:
    """The tenant's approved scripts (template registry, maker-checker), falling back to platform defaults."""
    return {k: templates.resolve(conn, tenant_id, f"voice.{k}", language).body for k in VOICE_KEYS}


_OTP_WORDS = re.compile(r"\b(otp|pin|cvv|one[- ]time|password)\b|ఓటీపీ|పిన్|ओटीपी|पिन", re.IGNORECASE)
_DIGITS = re.compile(r"(?:\d[\s-]?){4,8}")
_YES = re.compile(
    r"\b(i(?:'ll| will) pay|send (?:me )?(?:the |a )?(?:payment )?(?:link|it)|"
    r"link bhej\w*|bhej do link|pay kar (?:dunga|dungi)|pay chestanu|link pampandi)\b|"
    r"లింక్ పంపండి|చెల్లిస్తాను|కడతాను|लिंक भेज|भुगतान कर[ूँं]+ग[ाी]|भुगतान कर दू[ँं]ग[ाी]", re.I)
_LINK_REQUEST = re.compile(
    r"(?:please )?send (?:me )?(?:(?:a|the) )?(?:payment )?link(?: on whatsapp)?(?: please)?|"
    r"(?:please )?(?:link bhej(?:o| do)|bhej do link|लिंक भेज(?:ो| दो|ें|िए)|లింక్ పంపండి)", re.I)
_COMMITMENT = re.compile(r"\b(?:i(?:'ll| will) pay|pay kar (?:dunga|dungi)|pay chestanu)\b|"
                         r"చెల్లిస్తాను|కడతాను|भुगतान कर[ूँं]+ग[ाी]|भुगतान कर दू[ँं]ग[ाी]", re.I)
_UNCERTAIN = re.compile(
    r"\b(no|not|never|maybe|might|perhaps|unsure|possibly|if|try|don'?t|won'?t|can'?t|cannot|"
    r"nahi|nahin|mat|shayad|kadu|vaddu|ledu|what|why|how|should|could i|can i)\b|"
    r"[?？]|नहीं|मत भेज|शायद|नही |వద్దు|కాదు|లేదు|బహుశా", re.I)
_WRONG = re.compile(r"\b(wrong (?:person|number)|galat number|not my number)\b|गलत नंबर|రాంగ్ నంబర్|తప్పు నంబర్", re.I)
_DENIES_NUMBER = re.compile(
    r"(?:ఇది\s+)?నా\s+(?:phone\s+|ఫోన్\s+)?(?:number|నంబర్|నెంబరు|నంబరు|నెంబర్)\s+కాదు|"
    r"(?:यह|ये)\s+मेरा\s+(?:number|नंबर|नम्बर)\s+नहीं(?:\s+है)?|"
    r"(?:ye|yeh)\s+mera\s+number\s+(?:nahi|nahin)(?:\s+hai)?", re.I)
_PAID = re.compile(r"\b(already paid|paid (?:it |this )?yesterday|payment ho gaya|payment kar diya)\b|"
                   r"पहले ही पैसे दे|ఇప్పటికే కట్టేశా", re.I)
_DISPUTE = re.compile(r"\b(wrong amount|never signed up|galat charge|unauthori[sz]ed charge)\b|"
                      r"गलत राशि|తప్పుగా వసూలు", re.I)
_CALLBACK = re.compile(
    r"(?:please )?(?:(?:can|could|would) you )?call (?:me )?(?:later|in the evening|tomorrow(?: morning)?)"
    r"(?: please)?|baad mein call(?: karna)?|(?:बाद में|कल सुबह) (?:कॉल|फोन|फ़ोन|call) (?:करना|करें|कीजिए)|"
    r"(?:తర్వాత|రేపు ఉదయం) (?:కాల్|ఫోన్|call) చేయండి", re.I)
_QUESTION = re.compile(r"\b(what is this|how much|kis cheez)\b|किस लिए|దేని కోసం", re.I)
_HARDSHIP = re.compile(r"\b(lost (my )?job|hospital|medical|can'?t afford|hardship|emergency|complain)\b|"
                       r"\bnaukri (chali|gayi|chhoot)|\bpaise nahi h|\baspatal\b|\bshikayat\b|"
                       r"ఉద్యోగం పోయింది|ఆసుపత్రి|కట్టలేను|नौकरी चली|अस्पताल|शिकायत|पैसे नहीं", re.IGNORECASE)
_NOT_PAYING = re.compile(r"\b(won'?t|will not|not going to|can'?t|cannot|don'?t want to)\s+pay\b|"
                         r"nahi (karunga|karungi|dunga|dungi)|नहीं (कर[ूँं]+ग[ाी]|दूंगा)|కట్టను", re.IGNORECASE)
_STOP = re.compile(r"\b(stop|don'?t call|do not call|remove my number)\b|\bcall mat\b|\bphone mat\b|"
                   r"\b(do not contact|don'?t contact|unsubscribe|mat karo call)\b|फोन मत|कॉल बंद|ఫోన్ చేయకండి|"
                   r"(?:call|phone|कॉल|फोन|फ़ोन|కాల్|ఫోన్)[\s,.-]+(?:मत|नहीं करना|చేయకండి|చెయ్యకండి|వద్దు)|"
                   r"\b(?:call|phone)\s+(?:cheyakandi|cheyyakandi|vaddu)\b", re.IGNORECASE)


def redact_secrets(text: str) -> tuple[str, bool]:
    if _OTP_WORDS.search(text) or _DIGITS.search(text):
        redacted = _DIGITS.sub("[REDACTED]", text)
        return redacted, bool(_OTP_WORDS.search(text)) or redacted != text
    return text, False


def contact_intent(text: str, *, incomplete: bool = False) -> str | None:
    """An incomplete turn may block outreach but can never authorise it."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    text = re.sub(r"[\s,।.!?…-]+", " ", text).strip()
    if re.search(r"\b(?:do not|don't|never) (?:stop|remove|take (?:me|my number) off)\b|"
                 r"\bstop (?:the )?(?:payment|debit|subscription)\b", text):
        return "contact_review"
    if re.search(r"\b(?:take (?:my number|me) off|remove my number from) (?:the|your) "
                 r"(?:calling|call|contact) list\b", text):
        return "opt_out"
    if re.search(r"\b(?:remove me from (?:your|the) (?:call|calling) list|never (?:ring|call|contact) me|"
                 r"calls? (?:band|bund) (?:karo|kar do)|phone cheyaku|call cheyaku)\b|"
                 r"(?:कॉल|फोन|फ़ोन) (?:ना करें|न करें|बंद कर)|दोबारा मत (?:करना|करो)|"
                 r"(?:కాల్|ఫోన్|కాల్స్|call|phone) (?:చేయకు|చెయ్యకు|చేయకండి|చెయ్యొద్దు|ఆపండి|వద్దండి)", text):
        return "opt_out"
    if _STOP.search(text):
        return "opt_out"
    if re.search(r"कॉल मत|फ़ोन मत|कॉल नहीं करना|కాల్ చేయొద్దు|ఫోన్ చేయొద్దు|"
                 r"(?:call|phone|కాల్|ఫోన్) (?:చేయవద్దు|cheyoddu|వద్దు)|"
                 r"\b(?:no more calls|quit calling|don't ring|do not phone|mat karna call)\b", text):
        return "opt_out"
    if not incomplete and _CALLBACK.fullmatch(text):
        return None
    if incomplete or re.search(
        r"(?:^| )(?:no more|don't|do not|please don't|please do not|mat|vaddu|नहीं|मत|వద్దు)$|"
        r"(?:call|phone|कॉल|फोन|फ़ोन|కాల్|ఫోన్) (?:nahi|band|వద్|చేయ|నాకు వద్ద|చెయ్య)|"
        r"(?:^| )(?:please |mujhe |मुझे |నాకు )?(?:phone|call|कॉल|फोन|फ़ोन|కాల్|ఫోన్)$", text
    ):
        return "contact_review"
    return None


def intent_of(text: str) -> str:
    if contact_intent(text) == "opt_out":
        return "opt_out"
    if _WRONG.search(text) or _DENIES_NUMBER.fullmatch(" ".join(text.split()).rstrip(".!।")):
        return "wrong_person"
    if _HARDSHIP.search(text):
        return "hardship"
    from nirantar.security.guardrails import inspect

    if inspect(text)[1].rules:
        return "other"
    if _DISPUTE.search(text):
        return "dispute"
    if _PAID.search(text) and not _UNCERTAIN.search(text):
        return "already_paid"
    normalized = unicodedata.normalize("NFKC", text)
    if _CALLBACK.fullmatch(" ".join(normalized.split()).rstrip(".!?।")):
        return "callback_later"
    if _QUESTION.search(text):
        return "question"
    if _YES.search(text) and not (_NOT_PAYING.search(text) or _UNCERTAIN.search(text)):
        return "promise_to_pay"
    return "other"


@dataclass
class TurnResult:
    transcript_redacted: str
    intent: str
    reply_key: str
    reply_text: str
    action: Action
    reply_pcm: bytes
    stt_ms: int
    tts_ms: int
    secret_detected: bool
    intent_source: str = "rules"
    when: str | None = None


@dataclass
class CallSession:
    language: str
    merchant: str
    amount_text: str
    speech: SpeechProvider
    scripts: dict[str, str] | None = None     # approved scripts for this language; None → platform defaults
    script_language: str | None = None        # language the scripts are written in (TTS voice); default derived
    rate: int = 8000
    plan: str = ""
    due_text: str = ""
    understand: Understand | None = None
    tenant_id: str = ""                       # whose AI budget and usage log a model call counts against
    reprompts: int = 0
    explains: int = 0
    transcript_log: list[str] = field(default_factory=list)
    ended: bool = False
    strict_contact: bool = False

    def __post_init__(self) -> None:
        if self.scripts is None:
            self.scripts = platform_scripts(self.language)
        if self.script_language is None:
            has_own = templates.platform_default("voice.greeting", self.language) is not None
            self.script_language = self.language if has_own else "en"

    def _say(self, key: str) -> tuple[str, bytes, int]:
        assert self.scripts is not None
        body = self.scripts[key]
        if self.strict_contact and any(field in body for field in ("{amount}", "{plan}", "{date}")):
            raise VoiceUnavailable("caller identity unverified, review legacy script")
        text = templates.render(body, {"merchant": self.merchant, "amount": self.amount_text,
                                                    "plan": self.plan or "subscription",
                                                    "date": self.due_text or "the due date"})
        pcm, ms = self.speech.tts(text, self.script_language or self.language, self.rate)
        return text, pcm, ms

    def greeting(self) -> tuple[str, bytes, int]:
        return self._say("greeting")

    def turn(self, utterance_pcm: bytes) -> TurnResult:
        tr = self.speech.stt(utterance_pcm, self.rate, self.language)
        clean, secret = redact_secrets(tr.text)
        self.transcript_log.append(clean)             # only the redacted text is ever stored
        source, when = "rules", None
        rule = intent_of(clean)
        if tr.review and rule != "opt_out":
            intent = "contact_review"
        elif rule in ("opt_out", "wrong_person", "hardship"):
            intent = rule
        elif contact_intent(clean) == "contact_review":
            intent = "contact_review"
        elif secret:
            intent = "otp_guard"                      # never sent to a model, never re-read
        elif self.understand is not None:
            intent, when, source = self.understand(clean, self.language, rule, self.tenant_id)
        else:
            intent = rule
        if self.strict_contact and (intent == "other" or (
                intent in {"callback_later", "promise_to_pay"} and intent != rule)):
            # A model alone cannot authorise another contact or set a promise date.
            intent, when, source = "contact_review", None, "rules"
        action: Action = "none"
        if intent in _OUTCOMES:
            key, action, self.ended = _OUTCOMES[intent]
            if self.strict_contact and intent == "promise_to_pay":
                # A promise, a link request and successful delivery are three separate facts.
                words = unicodedata.normalize("NFKC", clean).strip().rstrip(".!।")
                parts = re.split(r"[,;।]|(?:\s+and\s+)", words, flags=re.I)
                requested = bool(_LINK_REQUEST.fullmatch(parts[-1].strip()))
                committed = bool(_COMMITMENT.search(words))
                if requested and (committed or len(parts) == 1 or (
                        len(parts) == 2 and parts[0].strip().casefold() in {"yes", "haan", "అవును", "हाँ"})):
                    intent = "promise_to_pay" if committed else "link_requested"
                    key, action = "goodbye", "send_link"
                elif committed:
                    key, action = "goodbye", "end_call"
                else:
                    intent, key, action = "contact_review", "goodbye", "end_call"
        elif intent == "otp_guard":
            key = "otp_guard"
        elif intent == "question" and self.explains < MAX_EXPLAINS:
            key, self.explains = "explain", self.explains + 1
        elif self.reprompts < 1:
            key, self.reprompts = "reprompt", self.reprompts + 1
        else:
            key, action, self.ended = "goodbye", "end_call", True
        try:
            text, pcm, tts_ms = self._say(key)
        except (VoiceUnavailable, httpx.HTTPError, ValueError, KeyError, IndexError):
            # A failed acknowledgement must not erase a stop, dispute or hardship report.
            if not self.ended or action == "send_link":
                raise
            text, pcm, tts_ms = "", b"", 0
        return TurnResult(clean, intent, key, text, action, pcm, tr.latency_ms, tts_ms, secret, source, when)
