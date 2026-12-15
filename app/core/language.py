"""Send people messages in their own language; the coordinator keeps working in English (owner B).

    language_for(person_ref) -> str     "es", "en", ... from what the person told us (default "en")
    outgoing(draft) -> dict             what actually goes to the person:
        {"lang", "subject", "body", "english_subject", "english_body", "translated": bool, "note"}

Drafts stay in English in the queue. outgoing() translates the approved English text once and stores
it in state/translations.json keyed by the exact English, so the preview the approver sees and the
message recorded in the outbox are the same text. Editing the English makes a fresh translation.
"""
from __future__ import annotations

import hashlib
import json
import re

from app import contract

NAMES = {"es": "Spanish", "pt": "Portuguese", "vi": "Vietnamese", "zh": "Chinese", "fr": "French",
         "ko": "Korean", "ar": "Arabic", "de": "German"}
# The footer every message needs, in the person's language, if a translation drops it.
FOOTERS = {"es": "De QWELL. Si prefieres no recibir estos mensajes, responde STOP."}
_STOP = re.compile(r"\bSTOP\b")
SYSTEM = ("You translate short emails from QWELL, a volunteer-run LGBTQIA+ nonprofit in Austin, into {lang}. "
          "Keep the warm, plain, direct voice and the informal 'you' (tú in Spanish). Keep these exactly as "
          "written: QWELL, GREATER, LGBTQIA+, every digit and amount, ISO dates like 2026-11-27, email "
          "addresses, URLs, and the word STOP in capitals (people reply STOP to opt out). Translate everything else, including "
          "month and weekday names and the last line. Add nothing. Return JSON only: {{\"subject\": \"...\", \"body\": \"...\"}}.")


def _path():
    return contract.STATE / "translations.json"


def _load():
    p = _path()
    return json.loads(p.read_text()) if p.exists() else {}


def _store(key, row):
    rows = _load()
    rows[key] = row
    contract.STATE.mkdir(exist_ok=True)
    _path().write_text(json.dumps(rows, indent=1, ensure_ascii=False))


def language_for(person_ref):
    try:
        from app.core.memory import person
        p = person(person_ref)
        return (p.current("language") or p.language or "en").lower()[:2]
    except Exception:
        return "en"


def _translate(subject, body, lang):
    from shared.llm import unverified_numbers
    from app.core.llmjson import ask_json
    out = ask_json(json.dumps({"subject": subject, "body": body}, ensure_ascii=False),
                   SYSTEM.format(lang=NAMES.get(lang, lang)), tag="b_translate", max_tokens=1500)
    t_subject, t_body = str(out.get("subject") or "").strip(), str(out.get("body") or "").strip()
    if not t_body:
        raise ValueError("empty translation")
    bad = unverified_numbers(t_subject + "\n" + t_body, subject, body)
    if bad:
        raise ValueError(f"numbers not in the English: {sorted(bad)}")
    if "QWELL" not in t_body or not _STOP.search(t_body):
        t_body = t_body.rstrip() + "\n\n" + FOOTERS.get(lang, "From QWELL. Reply STOP to opt out.")
    return t_subject or subject, t_body


def outgoing(d):
    lang = language_for(d.person_ref)
    row = {"lang": lang, "subject": d.subject, "body": d.body, "english_subject": d.subject,
           "english_body": d.body, "translated": False, "note": ""}
    if lang == "en":
        return row
    key = hashlib.sha1(f"{lang}\n{d.subject}\n{d.body}".encode()).hexdigest()[:16]
    hit = _load().get(key)
    if hit:
        return hit
    try:
        row["subject"], row["body"] = _translate(d.subject, d.body, lang)
        row["translated"] = True
        row["note"] = f"sent in {NAMES.get(lang, lang)}; English above is what the coordinator approved"
        _store(key, row)
    except Exception as e:
        row["note"] = f"No {NAMES.get(lang, lang)} version yet ({e}); held, not sent in English. Try again, or a person translates it."
    return row
