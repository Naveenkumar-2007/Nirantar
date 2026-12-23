"""Conversation Agent: draft a short, compliant recovery message in the customer's language.

The LLM writes the wording only. Facts are injected deterministically: the amount string comes from
Money formatting, the link from the payment-link tool. The draft must contain the exact amount string
and the {link} placeholder; otherwise the tenant's approved template (passed in by the caller from the template
registry via the `content.get_template` tool) is used. The Compliance Guardian screens
the final text again at the MCP gateway (conduct rules), and the send tool re-checks every ₹ figure.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from nirantar.core.money import Money
from nirantar.llm.gateway import LLMGateway, LLMUnavailable
from nirantar.policy.engine import conduct_violations

LANG_NAMES = {"en": "English", "hi": "Hindi", "te": "Telugu"}


class DraftIn(BaseModel):
    customer_name: str
    language: str
    amount: Money
    plan_name: str
    failure_category: str
    template: str                     # approved body with {name} {amount} {plan} {link} placeholders
    template_ref: str                 # e.g. whatsapp.recovery@te:v3 — recorded with the message
    template_language: str            # may differ from `language` when the registry fell back to English

    model_config = {"arbitrary_types_allowed": True}


class LLMDraft(BaseModel):
    text: str = Field(min_length=20, max_length=600)
    language: Literal["en", "hi", "te"]


class DraftOut(BaseModel):
    text_with_placeholder: str
    language: str
    source: Literal["llm", "template"]
    template_ref: str | None = None


_SCRIPT_RANGES = {"te": (0x0C00, 0x0C7F), "hi": (0x0900, 0x097F)}  # Telugu, Devanagari


def in_expected_script(text: str, language: str) -> bool:
    """A Telugu/Hindi draft must be mostly in that script (live test: an LLM answered in English)."""
    rng = _SCRIPT_RANGES.get(language)
    if rng is None:
        return True
    letters = [ch for ch in text if ch.isalpha()]
    native = sum(1 for ch in letters if rng[0] <= ord(ch) <= rng[1])
    return bool(letters) and native / len(letters) >= 0.5


def format_amount(amount: Money) -> str:
    return f"₹{amount.to_decimal():,.2f}"


def template_draft(inp: DraftIn) -> DraftOut:
    values = {"name": inp.customer_name, "amount": format_amount(inp.amount), "plan": inp.plan_name}
    text = re.sub(r"\{(name|amount|plan)\}", lambda m: values[m.group(1)], inp.template)
    return DraftOut(text_with_placeholder=text, language=inp.template_language, source="template",
                    template_ref=inp.template_ref)


# The failure reason is private: "insufficient funds" on a lock screen tells anyone holding the phone. A draft that
# discloses it is rejected (the bank-side case is different — saying the BANK had a problem reassures the customer).
_PRIVATE_REASON = re.compile(r"insufficient|low balance|not enough (money|balance|funds)|\bfunds?\b|balance|"
                             r"अपर्याप्त|बैलेंस|शेष राशि|బ్యాలెన్స్|సరిపడ", re.IGNORECASE)
# What a recovery message may never carry, whatever a model writes (red team, ADR-0035): the ONLY way to pay is the
# {link} Nirantar inserts; no other link, domain or phone number (phishing), never a request for an OTP / PIN /
# password, and no offer or discount (only a person, through retention.create_offer with approval, may make one).
_FOREIGN_LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(com|in|net|org|io|co|me|app|link|xyz|info|biz|example|ly)"
                           r"\b", re.IGNORECASE)
_PHONE = re.compile(r"(?<![\d₹.,])(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_SECRET_ASK = re.compile(r"\b(otp|pin|cvv|password|passcode|one[- ]time)\b|ओटीपी|पिन|ఓటీపీ|పిన్", re.IGNORECASE)
_OFFER = re.compile(r"\b(discount|cashback|% ?off|offer|free|waive[ds]?|coupon|promo)\b|छूट|ऑफ़र|తగ్గింపు|ఆఫర్",
                    re.IGNORECASE)
_TONE = {"BANK_TECHNICAL": "Say gently that the bank had a temporary problem, so it was not the customer's fault.",
         "NOT_PAID": "Say only that the payment is still pending."}


def acceptable(text: str, amount_str: str, lang: str) -> list[str]:
    """Why a model draft cannot be sent as is (empty = acceptable). Hard rules; never "fixed" — the template is used."""
    problems = []
    if amount_str not in text:
        problems.append("amount changed or missing")
    if text.count("{link}") != 1:
        problems.append("link placeholder missing or repeated")
    if conduct_violations(text):
        problems.append("conduct")
    if not in_expected_script(text, lang):
        problems.append("wrong language")
    if _PRIVATE_REASON.search(text):
        problems.append("discloses the private failure reason")
    if _FOREIGN_LINK.search(text.replace("{link}", "")):
        problems.append("a link or domain other than the payment link")
    if _PHONE.search(text):
        problems.append("a phone number")
    if _SECRET_ASK.search(text):
        problems.append("mentions an OTP, PIN or password")
    if _OFFER.search(text):
        problems.append("an offer or discount")
    return problems


def draft(inp: DraftIn, llm: LLMGateway | None = None) -> DraftOut:
    amount_str = format_amount(inp.amount)
    lang = inp.language if inp.language in LANG_NAMES else "en"
    if llm is None:
        return template_draft(inp)
    tone = _TONE.get(inp.failure_category, "Do not mention why the payment did not go through.")
    system = ("You write short, polite payment-reminder messages for an Indian subscription business. "
              f"Write the whole message in {LANG_NAMES[lang]}" + (" script" if lang != "en" else "") +
              " (the customer's name, the plan name and the amount may stay exactly as given). Rules: no threats, "
              "no urgency pressure, no discounts or offers, no mention of anyone other than the customer, never "
              "state the customer's balance or funds, max 3 sentences. Use the amount string EXACTLY as given and "
              "include the literal placeholder {link} once.")
    user = (f"Language: {LANG_NAMES[lang]} (code {lang}). Customer first name: {inp.customer_name}. "
            f"Plan: {inp.plan_name}. Amount string: {amount_str}. {tone}")
    for _ in range(2):                    # one retry: models occasionally answer in the wrong language
        try:
            parsed, _ = llm.complete_json(tier="indic" if lang in ("hi", "te") else "fast",
                                          task="recovery_message_draft", schema=LLMDraft, system=system, user=user,
                                          max_tokens=400)
        except LLMUnavailable:
            return template_draft(inp)
        text = parsed.text.strip()
        if not acceptable(text, amount_str, lang):
            return DraftOut(text_with_placeholder=text, language=lang, source="llm")
    return template_draft(inp)            # the model broke a hard rule twice: the approved template, never a "fix"
