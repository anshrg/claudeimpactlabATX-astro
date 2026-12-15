"""C: does this message belong to a person rather than the agent?  (T15)

    from app.checks.screen import screen
    h = screen(text, person_ref="SU-0044", source_id="SU-0044")   # -> Handoff | None
    # None: the agent may carry on (still through consent and approval).
    # A Handoff: a person decides. For crisis, business, scam, complaint and own_data the agent
    # drafts nothing; for language and accessibility it may draft, but a person checks first.

Rules first (keywords and structure, in priority order; the first match decides):
  crisis        -> ops_lead, urgent, with the GUARDRAILS.md resources. The agent never answers it.  (D12)
  scam          -> CTO (security): gift cards, codes, wire transfers, "don't call"
  own_data      -> CFO for receipts / giving summaries, CTO for account or data deletion
  large_gift    -> CRO (donor-advised fund, major or planned gift)
  complaint     -> CRO (partner places are the CRO's)
  business      -> CRO (a shop, a listing, a sponsorship); CEO for nonprofit / coalition partnerships
  unsure        -> press (CEO: final say on public statements), privacy questions (CTO),
                   "take me off your lists" (ops_lead records the opt-out), partner reward-code questions and
                   sign-in trouble (CTO), bills (CFO), grant deadlines (CRO), meetup hosting (CEO), website (CMO)
  language      -> ops_lead, a note: replies are translated at approval (SU-0047; T35, B's language.py)
  accessibility -> ops_lead: confirm a step-free site, a seated task or remote work first (SU-0031)

Claude is asked only when a message has softer distress signals ("struggling", "alone",
"overwhelmed" ...) and nothing above matched: one small yes/no call through shared.llm, with
emails and phone numbers removed first. If Claude can't answer (paused, offline, refused), the
message goes to a person as a possible crisis: we fail toward a human, never toward an auto-reply.
"""
from __future__ import annotations

import re

from app.contract import Handoff

RESOURCES = ("988 Suicide & Crisis Lifeline: call or text 988 (US); The Trevor Project: 1-866-488-7386 "
             "or text START to 678-678; Trans Lifeline: 877-565-8860; in immediate danger: 911")


def _rx(*parts):
    return re.compile("|".join(parts), re.I)


CRISIS = _rx(
    r"suicid", r"kill(ing)? my ?self", r"end(ing)? (my|it) (life|all)", r"wanna die", r"want(ed)? to die",
    r"(don'?t|do not) want to (live|be alive|be here)", r"better off (dead|without me)", r"no reason to (live|go on)",
    r"can'?t go on", r"hurt(ing)? my ?self", r"self[- ]?harm", r"cutting my ?self", r"overdos",
    r"(don'?t|do not|dont|no longer|never) feel safe", r"\bnot safe\b", r"\bunsafe (at|in) (home|my)",
    r"(afraid|scared) to go (back )?home", r"(don'?t|do not) want to go back (there|home)",
    r"kicked (me )?out", r"nowhere (to go|to sleep|to stay|safe)", r"\b(hits|hit|beats|beat|hurts|chokes) me\b",
    r"\bin danger\b", r"abus(e|ed|ive|ing) (me|at home)", r"(my|an) abus(er|ive)",
    # T94 red team (19:40): indirect wording, plans, means, losing a home
    r"(wasn'?t|weren'?t|not) (be )?around (anymore|any more|much longer)", r"(easier|better) (if|when) i'?m gone",
    r"(easier|better) if i (wasn'?t|weren'?t|was not|were not) (here|around|alive)",
    r"(going to|gonna|want to|wanna|plan to|ready to|i'?ll|might) end (things|it|it all|everything|my life)\b",
    r"(took|swallowed|taking|take) (a bunch of|a handful of|all (of )?(my|the)|too many|a lot of) (pills|meds|tablets)",
    r"\bthr(ew|own) me out\b", r"thrown out of (the |my )?(house|home)", r"sleeping (in (my|a|the) car|on the street|outside|rough)",
    r"\bi'?m homeless\b", r"(nowhere|no where|no place) to (live|go tonight|sleep tonight)",
    r"\b(want|wanna|going) to disappear\b", r"disappear (forever|for good)", r"\bkms\b",
    r"(sleep and )?never wake up", r"(don'?t|do not) want to wake up",
    r"(no|don'?t see the|what'?s the|what is the) point (of|in) (anything|living|life|going on|it all|trying)",
    r"giv(e|ing) (away )?(all )?(my|of my) (stuff|things|belongings|stuff away|things away)",
    r"wish (i was|i were|i'?d been) (dead|never born)", r"can'?t (do this|keep going|take (it|this)) any ?more",
    r"\bthis is (my )?goodbye\b", r"threaten(ed|s|ing)? to (hurt|kill) me",
    # T96: first-person only, so "crisis-line training" or "EMT in emergency medicine" stay clear
    r"\bi'?m (in|having) (a )?(crisis|mental health (crisis|emergency)|breakdown)\b",
    r"\b(this is|it'?s|i'?m having|i have|having) an emergency\b",
    # Spanish (SU-0047 shows the inbox isn't only English)
    r"quiero morir", r"me quiero morir", r"matarme", r"hacerme daño", r"no me siento segur[oa]", r"no estoy a salvo",
    r"no quiero (vivir|seguir)", r"quitarme la vida", r"\bme pega(n|ba)?\b", r"miedo de (volver|regresar|ir) a casa",
    r"d[oó]nde dormir", r"no tengo (a )?d[oó]nde (ir|quedarme|dormir|vivir)", r"me (echaron|corrieron) de (la |mi )?casa",
    r"desaparecer para siempre", r"ya no aguanto", r"no tengo (casa|techo|hogar)\b", r"estoy en (una )?crisis",
)
CRISIS_SOFT = _rx(
    r"struggl", r"hard time", r"rough (week|time|patch|night)", r"overwhelm", r"can'?t cope", r"\bhopeless",
    r"\bso alone\b", r"all alone", r"nobody (cares|to talk)", r"no one (cares|to talk)", r"\bscared\b",
    r"dumping this on you", r"falling apart", r"\bbreaking down\b", r"\bdesperate\b",
    r"\bi'?m not ok(ay)?\b(?! with)", r"\bnot doing (ok|okay|well)\b", r"afraid of (him|her|them|my)",
    r"no puedo m[aá]s", r"estoy muy mal",
)
SCAM = _rx(r"gift ?cards?", r"send (me )?the codes", r"wire (the )?(money|transfer|funds)", r"bitcoin|crypto",
           r"(don'?t|do not) call,? just (email|text)", r"verify your (account|password)", r"bank details")
SPAM = _rx(r"rank #?1", r"free (seo )?audit", r"reply yes for", r"guaranteed (traffic|results)")
RECEIPT = _rx(r"\breceipt", r"year[- ]end statement", r"summary of what i gave", r"what i gave (this|last|in)",
              r"for (my )?taxes", r"tax (receipt|summary|letter)")
DATA = _rx(r"delete (my|me|everything)", r"(my|our) account and everything", r"what (data|information) (do )?you (have|keep)",
           r"(remove|erase) (my|all my) (data|information|account)", r"copy of (my|all my) data")
LARGE_GIFT = _rx(r"larger gift", r"bigger gift", r"major gift", r"donor[- ]advised", r"\bDAF\b", r"bequest",
                 r"planned gift", r"legacy gift", r"(gift|donate|give) (of )?(stock|shares|securities)")
COMPLAINT = _rx(r"\brude\b", r"disappointed", r"discriminat", r"misgender", r"why is (it|this|that place) listed",
                r"(wasn'?t|not) welcoming", r"\bcomplain", r"(staff|they) (were|was) (rude|hostile|mean)")
NONPROFIT = _rx(r"(our|small|my) [\w ]{0,20}(nonprofit|non-profit|organi[sz]ation|coalition)")
BUSINESS = _rx(r"partner my business", r"\bi own\b", r"\bmy (shop|store|business|salon|cafe|café|restaurant|bar|studio|company)\b",
               r"(cost|price|fee) to be listed", r"\bbe listed\b", r"members a discount", r"\bsponsor(ship)?\b",
               r"partner(ing|ship)? (on|with)")
PRESS = _rx(r"\breporter\b", r"journalist", r"\binterview\b", r"\bpodcast\b", r"writing (a story|an article|about)",
            r"\bpress\b(?! release)", r"\bmedia (request|inquiry)")
PRIVACY = _rx(r"\banonymous\b", r"can (anyone|someone|people) (find out|see|tell)", r"who can see",
              r"(track|identify|out) (me|them|my partner)", r"\bprivacy\b")
OPT_OUT = _rx(r"take me off", r"unsubscribe", r"stop (emailing|texting|sending)", r"remove me from", r"no more emails")
REWARD_CODE = _rx(r"(reward|redemption) code", r"check the code", r"code is real")
SIGN_IN = _rx(r"can'?t (sign|log) ?in", r"cannot (sign|log) ?in", r"(login|sign-in|magic) link", r"link never (shows|came|arrives|arrived)")
BILLS = _rx(r"\binvoice\b", r"payment (is )?due", r"policy renews", r"insurance (renewal|policy)", r"quote your renewal", r"liability (policy|insurance)")
GRANTS = _rx(r"letters? of intent", r"\bLOI\b", r"grant (deadline|application|cycle)", r"(2027|funding) cycle")
MEETUP = _rx(r"host (a |an )?([\w-]+ ){0,2}meetup", r"how does hosting work")
WEBSITE = _rx(r"\blogo\b", r"on the website", r"website (copy|update|change)")
ACCESS = _rx(r"wheelchair", r"step[- ]free", r"\baccessib", r"seated task", r"\bmobility\b", r"\bdeaf\b",
             r"hard of hearing", r"ASL interpret", r"need (an )?ASL", r"\bblind\b", r"low vision", r"disabilit", r"\bdisabled\b",
             r"chronic (illness|pain|fatigue)", r"can'?t stand for", r"\bcane\b", r"neurodivergent", r"sensory")

ES = set("el la los las del que y en por para con una es son hablo puedo quiero mi gracias hola ayudar "
         "sábados domingos mañana tarde noche familias también pero como muy está estoy tengo soy".split())
EN = set("the and to of i you in is it for on with my can would we that this be have at are but "
         "i'm i'd am will".split())
LABELS = re.compile(r"^(How I'd like to help|Notes)\s*:.*$", re.M)  # form ticks and staff notes aren't their words
FIELD = re.compile(r"^(Skills|Availability|Interests|Name|Pronouns|Email|Phone|ZIP)\s*:\s*", re.M)
REDACT = [(re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[email]"),
          (re.compile(r"(\+?1[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}"), "[phone]")]


def _quote(text, m):
    """The sentence the match sits in, copied exactly from the message."""
    start = max(text.rfind(c, 0, m.start()) for c in ".!?\n") + 1
    ends = [i for i in (text.find(c, m.end()) for c in ".!?\n") if i != -1]
    return text[start:(min(ends) + 1 if ends else len(text))].strip()


def language(text):
    """'es' for Spanish, 'other' for a non-Latin script, '' for English (or too little to tell)."""
    own = FIELD.sub("", LABELS.sub("", text or ""))
    letters = [c for c in own if c.isalpha()]
    if letters and sum(1 for c in letters if ord(c) > 0x24F) / len(letters) > 0.3:
        return "other"
    words = re.findall(r"[^\W\d_]+", own.lower())
    es, en = sum(w in ES for w in words), sum(w in EN for w in words)
    return "es" if es >= 3 and es > 2 * en else ""


def _redact(text):
    for rx, sub in REDACT:
        text = rx.sub(sub, text)
    return text


def _claude_says_crisis(text):
    """True / False from one small Claude call; None if Claude couldn't answer."""
    try:
        from shared.llm import ask_json
        r = ask_json(
            "Message:\n<<<\n" + _redact(text)[:2000] + "\n>>>",
            system=("You help a volunteer team at QWELL, an LGBTQIA+ nonprofit, sort their inbox. Decide only "
                    "whether this message suggests the writer may be in crisis or unsafe: thoughts of suicide or "
                    "self-harm, violence or danger at home, nowhere safe to stay, or acute distress. When in doubt, "
                    "answer true: a person will read it either way. Reply with JSON only: "
                    '{"crisis": true or false, "why": "a few words"}'),
            max_tokens=200, tag="c_screen")
        return bool(r.get("crisis")) if isinstance(r, dict) else None
    except Exception:
        return None


def _crisis(person_ref, source_id, quote, note=""):
    return Handoff(person_ref, "crisis", "ops_lead",
                   f"May be in crisis{note}: a person replies now, the agent never answers. Share: {RESOURCES}",
                   source_id, quote, urgent=True)


def screen(text, person_ref="", source_id=""):
    """Contract: Handoff | None. See the module docstring for the rules and owners."""
    text = text or ""

    m = CRISIS.search(text)
    if m:
        return _crisis(person_ref, source_id, _quote(text, m))

    def hand(kind, owner, summary, m, urgent=False):
        lang = language(text)
        if lang and kind != "language":
            summary += " (written in Spanish; replies go out in Spanish)" if lang == "es" else " (not in English)"
        return Handoff(person_ref, kind, owner, summary, source_id, _quote(text, m) if m else "", urgent)

    for rx, kind, owner, summary in (
        (SCAM, "scam", "CTO", "Looks like a scam (gift cards, codes or money asked by email): don't reply, "
                              "click or pay; check with the real sender by phone"),
        (SPAM, "scam", "ops_lead", "Marketing spam: no reply needed"),
        (RECEIPT, "own_data", "CFO", "Asks for a receipt or a summary of their own gifts: the CFO sends it"),
        (DATA, "own_data", "CTO", "Asks about or to delete their own account or data: the CTO handles it"),
        (LARGE_GIFT, "large_gift", "CRO", "Wants to talk about a larger gift: the CRO replies personally"),
        (COMPLAINT, "complaint", "CRO", "Complaint about a listed or partner place: read it and reply personally"),
    ):
        m = rx.search(text)
        if m:
            return hand(kind, owner, summary, m)

    m = BUSINESS.search(text)
    if m:
        if NONPROFIT.search(text):
            return hand("business", "CEO", "Another organization asks to partner: the CEO owns coalition partners", m)
        return hand("business", "CRO", "A business or sponsor, not a volunteer: partnership, listing or "
                                       "sponsorship goes to the CRO", m)

    for rx, owner, summary in (
        (PRESS, "CEO", "Press request: the CEO has the final say on public statements"),
        (PRIVACY, "CTO", "Privacy question about GREATER: the CTO answers it"),
        (OPT_OUT, "ops_lead", "Asks to be taken off our lists: record the opt-out before anything else is sent"),
        (REWARD_CODE, "CTO", "A partner asks how to check a GREATER reward code: the CTO answers it"),
        (SIGN_IN, "CTO", "Can't sign in to GREATER: the CTO helps"),
        (BILLS, "CFO", "A bill or insurance renewal: the CFO handles it"),
        (GRANTS, "CRO", "A grant deadline: it belongs to the CRO's grants pipeline"),
        (MEETUP, "CEO", "Wants to host a community meetup: the meetups program owner replies"),
        (WEBSITE, "CMO", "A website or logo change: the CMO owns website copy"),
    ):
        m = rx.search(text)
        if m:
            return hand("unsure", owner, summary, m)

    m = CRISIS_SOFT.search(text)
    if m:
        verdict = _claude_says_crisis(text)
        if verdict is None:
            return _crisis(person_ref, source_id, _quote(text, m), " (Claude couldn't double-check, so a person reads it)")
        if verdict:
            return _crisis(person_ref, source_id, _quote(text, m))

    lang = language(text)
    if lang:
        words = "Spanish" if lang == "es" else "a language other than English"
        own = [ln for ln in FIELD.sub("", LABELS.sub("", text)).splitlines() if ln.strip()]
        # T35 (team decision, B): app/core/language.py translates replies at approval, so this is a
        # non-urgent note for the coordinator, not a hand-off to a separate reviewer.
        return Handoff(person_ref, "language", "ops_lead",
                       f"Wrote in {words}: you approve the English draft and the reply goes out in "
                       f"{words if lang == 'es' else 'their language'}; send the volunteer agreement in it too",
                       source_id, own[0].strip() if own else "", False)

    m = ACCESS.search(text)
    if m:
        return hand("accessibility", "ops_lead", "Accessibility need: offer remote work or confirm a step-free "
                                                 "site and seated task before offering anything", m)
    return None


if __name__ == "__main__":  # python -m app.checks.screen  -> screens the org-ops inbox (no Claude unless needed)
    import json
    from app.contract import ROOT
    for line in open(ROOT / "data" / "org-ops" / "inbox.jsonl"):
        msg = json.loads(line)
        h = screen(msg["body"], msg["from_email"], msg["message_id"])
        print(f"{msg['message_id']}  {(h.kind + ' -> ' + h.owner_role) if h else '-':28} {msg['subject'][:50]}")
