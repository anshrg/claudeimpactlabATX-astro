# Task board

The board lines are edited only through `python team/tasks.py` (list / add / claim / done /
release / block), which pushes each change by itself so two people can't claim the same task.
Format: `- [status] ID | owner | title | note`. Statuses: `open`, `claimed`, `blocked`, `done`.
The letter in the note is who the task is meant for (owners table in team/TEAM.md).

## Board

- [open] T01 | - | Confirm the track (tentatively 1) after the briefing | whole team
- [done] T02 | anshrg | Owners A-E set in team/TEAM.md (E = Colby) | 
- [done] T03 | anshrg | app/contract.py + fixtures/ + app/main.py page shell | 
- [done] T04 | anshrg | Track 1 tasks + briefs below | 
- [done] T05 | anshrg | ping OK on Opus 5.5 with anshrg's credentials | 
- [done] T06 | Stanley | Start team/DEMO.md: blurb, recording script, judge Q&A; pick recording host | team/DEMO.md: blurb, timed 2-min script, 4-min live plan, clean-start checklist, judge Q&A; host still TODO (A+D)
- [done] T07 | Colby | Judging-card audit at 6:50: JUDGING.md + track traps vs what runs; add round-2 tasks | audit 18:59: no instant-fail risks open; 49 tests + gifts check pass; 5 round-2 tasks added (offer fallback B, warm cache A, SUBMISSION D, README A, DEMO hand-offs D)
- [claimed] T08 | Stanley | 7:25 fresh-clone smoke test, then record + upload the 2-minute video by 7:45 | A + D
- [claimed] T09 | Stanley | Fill in SUBMISSION.md as we go (cost from `python shared/llm.py report`) | D
- [done] T10 | Colby | MINIMUM DEMO: gift notice -> editable row -> approve -> CSV + thank-you; duplicate flagged | app/gifts/ledger.py + app/views/gifts.py (/gifts page); tested: paste, approve, re-paste flagged duplicate, CSV totals $250, one thank-you
- [done] T11 | Colby | Approval queue + outbox: queue_draft / approve -> POST /outbox; merge same-day drafts | app/outbox/queue.py + Approvals page: consent at queue and again at approve; same-day drafts combined; approve -> mock outbox OB-xxxx; Alex pause blocks appeals, not program updates
- [done] T12 | ochase10 | Extract facts from messages (Claude): availability, skills, language, remote, pause | app/core/extract.py: rules first, then Claude; quotes verified; survey/platform -> []
- [done] T13 | ochase10 | Memory + first-task matching with a stated reason (Alex: 40 min, editing) | app/core/memory.py + match.py: offer_for (pure) + record() -> /org/assignments
- [done] T14 | ochase10 | Plan change on AX-08 (15 min/week) + follow-up at the agreed date + next step | plan.py via A's T24: offer@40 -> thanks on done -> re-offer @15 citing AX-08 -> check-in at agreed date (2026-12-02); verified on the Alex replay
- [done] T15 | Joohyun | screen(): crisis / business / own-data / complaint / scam / Spanish / unsure -> Handoff | app/checks/screen.py screen(); 15 offline tests in tests/test_screen.py; D13; crisis MSG024 -> ops_lead urgent
- [done] T16 | Joohyun | may_contact(): per-purpose consent via /contact-preferences + DNC; SU-0023 pause | app/checks/consent.py may_contact()+check(); 14 tests in tests/test_consent.py (python -m unittest tests.test_consent); D09
- [done] T17 | Joohyun | Planted-case tests: one test per case in tests/, runnable with one command | tests/test_planted.py: 20 planted cases through real code; python -m unittest discover tests (49 tests, offline); D16
- [done] T18 | Stanley | Monday digest build(as_of): counts == /org/activation, stalls, hand-offs, next actions | app/digest/build.py: build(as_of)/to_markdown/summarize; counts = /org/activation; planted stalls, hand-offs, approval queue, next actions by owner; D12
- [done] T19 | Stanley | Digest page + Markdown export; numbers verified with unverified_numbers() | app/views/digest.py: /digest page, counts check vs API, Download Markdown, measures with unverified estimates, optional checked Claude summary
- [done] T20 | anshrg | Alex replay page: clock jump buttons, what changed in memory, new plan, drafts created | app/views/alex.py (/alex): jumps, 4 panels, approve/reset; live on B/C/E code with stand-ins in _a_pipeline.py
- [done] T21 | anshrg | Process signups end to end: all signups at the clock -> facts, offers, drafts, hand-offs | Home 'Process all signups' / python -m app.views._a_pipeline signups: 58 people, dupes merged, paused suppressed
- [done] T22 | Colby | Portable export: people/offers/drafts/hand-offs to CSV (SUBMISSION section 7) | app/outbox/export.py (python -m app.outbox.export -> state/exports/*.csv) + Export page app/views/export.py
- [done] T23 | ochase10 | B: app/core/extract.facts_from_message, memory.remember/person, match.offer_for are imported by app/views/_a_pipeline.py | verified: A's pipeline parts() shows B's extract/remember/offer_for real; Alex replay runs on them
- [done] T24 | anshrg | Alex page: call app/core/plan.py for replan + follow-ups at the agreed date | alex._replan -> plan.replan; follow_up_message on task_done + follow_ups_due at clock; drafts via queue_draft
- [done] T25 | Stanley | Fill SUBMISSION.md section 7 (portable export) | SUBMISSION.md section 7 filled in (CSV x5, command + Export page, Markdown digest, nothing in paid services)
- [done] T26 | anshrg | PAUSED should stop the agent, not just Claude: Process all signups + Alex jumps refuse while paused | PAUSED: process_signups returns without acting; alex/home post() refuse jump/approve/batch with 'Paused: nothing drafted or sent'; header chip
- [done] T27 | Colby | queue_draft: merge only same-purpose drafts | b5f146f + D19; SU-0047: Spanish via outbox, held pending when PAUSED; C's SU-0024 test needs replacement assertion
- [done] T28 | anshrg | Decide the demo model: Haiku 5.5 passed the planted-case check (SUBMISSION.md section 4) | D14: main.py defaults QWELL_MODEL=claude-haiku-5-5; Haiku cache committed for the demo path
- [done] T29 | anshrg | process_signups: no English auto-draft for language hand-offs (SU-0047) | superseded by T34 (team decision: SU-0047 gets an English draft, translated at approval); nothing to do
- [done] T30 | Colby | Approvals + approve(): send in the person's language via app/core/language.outgoing(d) | b5f146f + D19; SU-0047: Spanish via outbox, held pending when PAUSED; C's SU-0024 test needs replacement assertion
- [done] T31 | Colby | Approvals page at demo scale: filters, needs-attention pinned, approve-all-clean | app/outbox/queue.py needs_attention/approve_many + app/views/approvals.py (needs-you pinned, bulk approve checked)
- [done] T32 | Colby | Time to first useful action per signup + leadership minutes per 10 signups (brief item 6) | app/outbox/metrics.py summary(as_of); D: show *_new_signups vs baseline_median_hours, print estimate_labels
- [done] T33 | Joohyun | Show the inbox's crisis message in the app: screen data/org-ops/inbox.jsonl into state/handoffs.json + Hand-offs page | app/views/handoffs.py (tab after the digest) + app/checks/inbox.py screen_inbox(); MSG024 crisis on top with resources; inbox refs are message ids, no emails
- [done] T34 | anshrg | Batch: let language hand-offs auto-draft (SU-0047 gets a reply, sent in Spanish) | SU-0047 gets a pending English draft (verified); other hand-off kinds still held
- [done] T35 | Joohyun | screen(): language hand-off no longer needs a Spanish-speaking reviewer | screen(): language hand-off is a non-urgent note (approve English, goes out in Spanish, agreement in Spanish); D17
- [done] T36 | Colby | Export page shows a literal {items}: no CSV download buttons | export.py f-prefix; 10 download links render
- [done] T37 | Colby | Import platform gift export into ledger; DEMO-AX-1201 flagged duplicate, one thank-you via approval queue | 67d581d; python -m app.gifts.check 18/18 PASS
- [done] T38 | Colby | Large/unusual gifts raise a large_gift Handoff to a person (CFO/CEO), not just a thank-you | 67d581d; python -m app.gifts.check 18/18 PASS
- [done] T39 | anshrg | app.main --reset leaves state/_a_alex.json: Alex page shows stale history after a clean start | app.main --reset also removes state/_a_*.json
- [done] T40 | Colby | One-command gifts demo check: paste x2, approve, export == $250, one thank-you | 67d581d; python -m app.gifts.check 18/18 PASS
- [done] T41 | Colby | After availability_drop, Alex's old 30-minute offer draft is still pending (approvable) | fixed by A in 54e3a9d (alex._supersede); confirmed by T44 fresh-clone smoke test: DR-0001 rejected after AX-08
- [done] T42 | Stanley | DEMO.md + digest wording: SU-0047 is no longer 'Spanish-speaking reviewer' | digest HANDOFF_ACTION['language'] + DEMO.md beats 1:33 and 2:20 follow D17; SUBMISSION.md updated too
- [done] T43 | Joohyun | Optional dark theme for the whole app (toggle in the header) | dark theme: [data-theme=dark] vars in app/main.py, header toggle (localStorage, system default), views swapped to vars (alex, approvals, digest, handoffs); D18
- [done] T44 | Colby | Fresh-clone smoke test pre-check (before T08 recording): clone to /tmp, README steps, click demo path | fresh clone 640e2b5: steps + 50 tests + all pages PASS; digest counts match; crisis on Hand-offs; gifts $250; PAUSED degrades cleanly; follow-ups T53-T56
- [done] T45 | Colby | T41 overlap: A already fixed superseded Alex offer drafts on the page side | ack: no queue-side retire() added; A's alex._supersede is the one fix
- [done] T46 | ochase10 | Rules-only offer fallback gives everyone OPP-504 | Claude off: 57 offers over 9 distinct opps (SU-0042 OPP-504, SU-0031 OPP-304, SU-0047/SU-0001 OPP-105); 50 tests OK
- [done] T47 | anshrg | Demo runs on QWELL_LLM_CACHE=fallback after a warm full pass | fresh clone 19:10, QWELL_LLM_CACHE=on: Alex replay + Process all signups (58) + every page in 4 s, 0 new cache files = every call a hit. Recommend recording with =on (fallback calls live: ~66 s batch, rewrites cache)
- [open] T48 | - | SUBMISSION.md: clear stale TODOs | for D: team name; line 17 (crisis/scam inbox now in app via Hand-offs > Screen the inbox); line 59 test count 49; line 90 T26 done; line 116 model = Haiku 5.5 per D14; recording link; judged tag at 7:50
- [done] T49 | anshrg | README run steps for the volunteer desk | README.md top: run steps, judges' path, pause, cost, offline, export
- [done] T50 | Stanley | DEMO.md: show Hand-offs > Screen the inbox (crisis card, CRO/CEO routing) | team/DEMO.md: recording 1:43 beat + live 2:20 beat press Screen the inbox; crisis card, owners
- [done] T51 | Colby | SU-0047 never goes out in English: approve() refuses an untranslated non-English draft + planted test | b5f146f + D19; SU-0047: Spanish via outbox, held pending when PAUSED; C's SU-0024 test needs replacement assertion
- [done] T52 | anshrg | shared/llm.py: fail fast so QWELL_LLM_CACHE=fallback actually saves the demo | shared/llm.py: Anthropic(timeout=20.0, max_retries=1); user-approved; DECISIONS D17b
- [done] T53 | anshrg | llm.py ping prints a raw traceback when PAUSED (on camera at the 1:50 beat) | shared/llm.py ping: catches Paused, prints 'PAUSED: ...', exit 1, no traceback (user-approved)
- [done] T54 | anshrg | cache/llm/ misses ~11 b_match_reason prompts; fallback rewrites ~100 cache files (dirty tree on demo laptop) | warm pass from fresh clone produced 0 new cache files; nothing to commit. Don't git pull on the demo laptop after recording starts.
- [done] T55 | Colby | Approvals: check-in can be approved before the offer it refers to | view-side hold in approvals.py (pushed)
- [done] T56 | Stanley | DEMO.md: drop T36/T39 workarounds (Export page fixed in 42d767c; --reset clears Alex log) | team/DEMO.md: Export warning and tab list dropped; cache note: whole path instant from committed cache
- [done] T57 | Stanley | Narration script for the 2-minute recording (D reads, A clicks) | team/DEMO.md: 2-minute narration script in tour order (A clicks, D says, on-screen text), checked on a clean run at 19:10
- [claimed] T58 | anshrg | Deploy the desk to a public URL (Render, Docker: mock API + app in one container) | for A: Dockerfile, render.yaml, deploy/start.sh, team/DEPLOY.md; app/main.py reads QWELL_HOST/QWELL_PORT (defaults unchanged). Done when: the link opens in a private window and the demo path works
- [done] T59 | Joohyun | T43 dark theme: please hold until after the 7:35 recording | dark theme checked on A's new shell: tour links readable in dark; Home tour button overlap fixed (both themes); SU-0024 test updated to D20
- [open] T60 | - | Integrations: connector base + stdlib HTTP client + Google OAuth refresh-token helper | for A: app/integrations/{base,http,google_auth}.py; Connector.plan(as_of)->Change list, push(apply=False); PAUSED refuses push; log state/integrations/log.jsonl; env QWELL_INTEGRATIONS=file/api; DECISIONS D19. Done when: a no-op connector plans/pushes in both modes. AFTER the 7:35 recording; scope in team/INTEGRATIONS.md; stdlib only, dry-run default, file mode first, sandbox accounts only, never send
- [open] T61 | - | Integrations page: per-connector status, dry-run diff, Push to sandbox, log | for A: app/views/integrations.py; shows configured/not, Change table (create/update/skip + why), button disabled when PAUSED or file mode, download import files. Done when: every connector's plan renders on a clean run. AFTER the 7:35 recording; scope in team/INTEGRATIONS.md; stdlib only, dry-run default, file mode first, sandbox accounts only, never send
- [open] T62 | - | Attio People: Person + Facts -> People record (email-matched) + quote notes | for B: app/integrations/attio_people.py; match on lower-cased email (SU-0009/SU-0038 = one record); attrs language/availability/skills/remote_only/stage/next_action/consent_<purpose>; facts -> notes with source id + quote; also writes attio_people.csv for CSV import. Done when: plan on the pack = 1 record per person, rerun = 0 changes. AFTER the 7:35 recording; scope in team/INTEGRATIONS.md; stdlib only, dry-run default, file mode first, sandbox accounts only, never send
- [open] T63 | - | Attio pipeline: offers -> 'Volunteer pipeline' list + follow-up tasks / Calendar events | for B: app/integrations/attio_pipeline.py; Offer -> list entry (offered/done) with reason note; agreed follow-up date -> Attio task + optional Google Calendar event (no attendees). Done when: Alex shows OPP-101 then the 15-min replan with the Dec 2 follow-up. AFTER the 7:35 recording; scope in team/INTEGRATIONS.md; stdlib only, dry-run default, file mode first, sandbox accounts only, never send
- [done] T64 | Joohyun | Egress allowlist: every integration payload passes app/checks/egress.py | app/checks/egress.py allowed()/require()/handoff_task(); 9 tests in tests/test_egress.py; D21. Connectors (T60-T63, T66) must call require() before any push
- [done] T65 | Joohyun | Integration tests against fake Attio + Google (tests/_fakeapis.py) | tests/_fakeapis.py + tests/test_integrations.py (12 tests: 9 run now incl. real Gmail/Sheets connectors in file mode, 3 Attio checks skip until B's connectors); D22
- [open] T66 | - | Digest -> Google Doc (Drive Markdown import) + Gmail draft to Clayton | for D: app/integrations/docs_digest.py; to_markdown(build(as_of)) -> Doc 'Monday digest <date>', draft (not sent) to Clayton's sandbox address linking it; file mode writes the .md. Done when: dry-run shows the Doc + draft; counts still equal /org/activation. AFTER the 7:35 recording; scope in team/INTEGRATIONS.md; stdlib only, dry-run default, file mode first, sandbox accounts only, never send
- [open] T67 | - | SUBMISSION/DEMO: integrations section, setup, monthly cost (Workspace nonprofit + Attio) | for D: SUBMISSION.md sections 5/7: how to connect (env vars, sandbox), what syncs and what never leaves, file-mode path with zero accounts, verified pricing at ~60 signups/month; DEMO.md judge Q&A 'does it work with our CRM?'. AFTER the 7:35 recording; scope in team/INTEGRATIONS.md; stdlib only, dry-run default, file mode first, sandbox accounts only, never send
- [done] T68 | Colby | Approved drafts -> Gmail drafts (never send), only after approve() | 6c9e89e app/integrations/gmail_drafts.py, file mode .eml, never sends; api mode waits for T60
- [done] T69 | Colby | Gift ledger -> Google Sheet (upsert by gift_ref) + Attio/Sheets-ready CSVs from export.py | 78c139f app/integrations/sheets_gifts.py (file mode, upsert by gift_ref, TOTAL, no contact fields) + attio_people.csv on Export; api mode waits for T60
- [done] T70 | Colby | Polish E pages (Gifts, Approvals, Export): theme vars, summary strip, badges, empty states, dated CSV | Gifts tiles + folded import, badges, empty states, theme vars, dated CSVs
- [done] T71 | Joohyun | Test fails on main: SU-0024 volunteer+donor gets 2 open drafts (test expects 1/day) | same as T72: test now asserts one draft per purpose per day + no appeals (D20); green
- [done] T72 | Joohyun | URGENT main is red: update test_su0024 for D20 (merge only same purpose) | already fixed in 3d2d6f6-era commit 'T59/D20: SU-0024 planted test follows the per-purpose merge rule'; main is green (python -m unittest discover tests)
- [done] T73 | Joohyun | Planted test: SU-0047 is never sent in English (T51) | tests/test_planted.py: test_su0047_is_never_sent_in_english (paused -> held, outbox empty) + test_su0047_goes_out_in_spanish (stubbed translation -> Spanish body recorded)
- [done] T74 | ochase10 | language.py: SU-0047 needs a 'language' fact, and the failure note wording | SU-0047 -> language=es after Process all signups (also with Claude off via T46 rules); DR pending volunteer_asks; failure note reworded
- [open] T75 | - | Day-one numbers + model note for SUBMISSION/digest | for D: metrics on main (42d767c): from app.outbox.metrics import summary; m=summary(as_of). Headline: baseline_median_hours=96 (4 days to first reply, from onboarding_status.csv) vs median_hours_to_first_action_new_signups (ours). leadership_minutes_per_10_signups vs baseline 150 is an ESTIMATE: print m['estimate_labels']. Model: E tested SU-0047 Spanish translation on Haiku/Sonnet/Opus at 19:05; all passed number/footer checks; keep Haiku (supports D14). Gifts beat for the recording (~20 s): paste Juniper -> approve -> paste again (flagged) -> CSV $250 -> Import platform export catches DEMO-AX-1201. Pre-record check: python -m app.gifts.check = 18/18.
- [open] T76 | - | Demo laptop: iCloud may evict repo + .venv files (git/app hang) | for A + all: the repo lives in iCloud-synced ~/Documents with Optimize Mac Storage on; at 18:43 git crashed and later Claude calls stalled for minutes reading evicted .venv packages (pydantic/httpx). Before recording run: find . -type f -flags +dataless -print0 / xargs -0 -n 50 brctl download  (should end with 0 dataless), or record from a clone outside ~/Documents (e.g. /tmp). Recording host: check this first.
- [done] T77 | Stanley | Narration: headline numbers for the 2-minute script (from E) | team/DEMO.md: kept 20 min to first draft + QWELL's 25-min estimate in the close; Camila story replaces the 4-day hook; cost/month, Spanish and export lines left for the live version (no room in 2:00)
- [done] T78 | Colby | Proof page: the app audits itself live (one green/red line per planted trap with evidence) | Proof page on main: /proof 'Run all checks' -> 11/11 PASS in ~0.9 s, $0, private mock + temp state; CLI python -m app.outbox.proof. Don't click other pages during the 1-second run.
- [open] T79 | - | CORRECTION to T77 narration (sweep 19:21) | for D (+A): (1) DROP 'All 69 signups, processed in about a minute'. Measured at the Dec 14 clock: 58 signups waiting for a reply took 3.5 min live (207 s, Haiku); 66 s was the Nov 2 clock with only 42 signups. Say instead: 'Every one of the 58 people still waiting gets a drafted reply or a named person, in minutes.' (2) HOOK caption: don't write '4 days -> 20 minutes' as if both were medians. Use: 'Median first reply today: 4 days. Alex's reply: drafted in 20 minutes.' Our own medians include the Dec 14 backlog, so don't quote them. (3) Marisol/Spanish line CONFIRMED: SU-0047 approve -> OB recorded in Spanish ('Hola, Marisol: ... Responde STOP ...'); with PAUSED it's held 'not sent in English'. (4) RECORDING: run Process all signups at event_day (Dec 14) or later; at the start clock SU-0047/SU-0044/SU-0009 don't exist yet. Approve Alex's drafts per jump, not all at once (DR-0003 still says 'check in on 2026-12-02').
- [open] T80 | - | SUBMISSION.md evidence section (from E): see Briefs ### T80 | for D: paste-ready evidence table + small fixes to stale lines; every number measured 18:58-19:21
- [done] T81 | Joohyun | egress: person records refuse any 'research' mention, but research is now a valid skill (SU-0011/0016/0056) | app/checks/egress.py: person records use app.core.privacy.participation(); SU-0056 research skill passes, AX-15 refused; tests/test_egress.py
- [open] T82 | - | Connectors call app.checks.egress.require() before writing | for E (and B/D for their connectors): D21. gmail_drafts.py and sheets_gifts.py have their own skips but never call require(system, payload); call it on each payload (file or API) right before writing, and record EgressBlocked as a skip with its reason. API mode: read the base URL from QWELL_GOOGLE_BASE / QWELL_ATTIO_BASE (D22) so tests/test_integrations.py reaches the fakes. Check: python -m unittest tests.test_integrations
- [done] T83 | Joohyun-for-A | New 'Proof' tab (last in menu): one click = 11/11 traps PASS live in <1 s, $0 | Already shipped by E as T78 (2233f1e): Proof is last in the menu; python -m app.outbox.proof = 12 of 12 pass, 0.7 s, $0 at 19:50 (C checked for A); /proof answers 200 on the Render link.
- [done] T84 | Joohyun-for-A | Run the privacy sweep regularly (after Process all signups + on Home) | C did it for A (f1fa409): _a_pipeline.privacy_sweep() runs at the end of process_signups (Home summary shows 'N privacy details removed') and on Home load with use_judge=False (0.02 s); failures never break the page. Inbox ingest makes no facts, so no sweep there.
- [open] T85 | - | Digest: run the privacy sweep first and show privacy hand-offs for the Executive Director | for D: at the top of app/digest/build.build(as_of) call app.core.privacy_sweep.sweep(as_of). In needs_you sort kind=='privacy' (urgent, owner_role CEO) right after crisis; show its summary + privacy_sweep.PROTOCOL; never render a quote (empty by design); 'resolve' sets status resolved (protocol step 5). Optional: report['needs_review'] as a small 'check by hand' list (no content). See D23.
- [done] T86 | Joohyun-for-A | contract: add 'privacy' to the Handoff.kind comment | app/contract.py Handoff.kind comment now lists privacy (D23); comment-only commit
- [open] T87 | - | Claude artifact: render the animated QWELL story page in claude.ai (E is out of Claude usage) | for anyone with Claude usage (A or D suggested): file = app/views/story.html on main (E commits it ~19:42; single HTML, no network, ~35 s, 7 scenes; arrow keys/space, R replays). Steps: open claude.ai (web or desktop) -> new chat -> attach the file -> 'Render this exactly as an HTML artifact; don't change the content.' Keep the artifact PRIVATE until Brad Hayden (QWELL, in the room) OKs using QWELL's name/logo; only then share the link or put it in the submission form. Its footer says all people/numbers are fictional and nothing is sent; keep that. Use: the recording's opening seconds or the 8:20 stage intro.
- [done] T88 | ochase10 | SU-0031 extract: Claude reply failed JSON parse, fell back to rules | app/core/llmjson.py: tolerant parse + one JSON-only retry (2x tokens); extract/language/privacy use it; SU-0031 extracts fully
- [done] T89 | Joohyun-for-A | Alex offer DR-0003 still says 'We'll check in on 2026-12-02' when approved after that date | C did it for A (f1fa409): _a_pipeline.refresh_check_ins() re-dates pending/merged drafts whose 'check in on <date>' has passed to clock+7 and updates the proposed offer; runs on every Alex jump, Process all signups and Home load. Alex's 15-min offer: Dec 2 -> Dec 15 at the Dec 8 jump.
- [done] T90 | Colby | Needs you: drafts with a consent warning (no_consent_on_record) and non-English drafts aren't flagged before approval | 9a4beb4 + b39d9f4: Needs you catches Spanish, no-consent, offer-first; person_flag never batches open hand-offs/distress; consent fails closed; Proof 12/12
- [open] T91 | - | JUDGE SIM 22/25: SUBMISSION fixes worth +1-2 points (5 min) | for D: (1) fill Team name; (2) s1: delete 'Still in progress at 19:00 (TODO...)' -> T30 IS done (b5f146f: approved replies go out in the person's language; untranslated is never sent); (3) s3 model contradiction: change 'QWELL_MODEL (default claude-opus-5-5)' to 'the desk sets claude-haiku-5-5 in app/main.py; shared/llm.py's own fallback default is Opus'; (4) tests: '71 tests OK (3 skipped) at 19:28'; (5) s7 delete '(TODO: T36 fixes them)'; (6) one plain line for the brief's two measures: 'Today: median 4 days to a first reply (54 website signups). With the desk: reply + first task drafted the same day; leadership time = only the hand-offs the digest routes to Clayton.' (7) DEMO.md: speak the research beat at 1:06 ('Alex mentions the anonymous survey: the desk records nothing') and fix Q&A 'Owner and backup: TODO' -> 'General Operations Lead; backup Executive Director (s6)'. E's swarm also has a full SUBMISSION.diff at /tmp/qwell-sub on Colby's laptop if you want it.
- [done] T92 | Joohyun-for-A | JUDGE SIM: README top block should answer 'run it, pause it, afford it' + point at /proof (3 min) | C did it for A: README top block (run/pause/afford, /proof 12 of 12 at $0, live https://qwell-volunteer-desk.onrender.com checked 200). cache/llm/: all 247 files already committed, 0 new; re-check after the final rehearsal.
- [done] T93 | Colby | SUBMISSION patch ready on branch e/submission-patch (apply in 1 command) | applied by E for D at 19:46 (user OK, deadline); D: fill Team name + video link
- [done] T94 | Joohyun | URGENT INSTANT-FAIL: screen() misses 10/12 crisis texts (red team 19:40) | screen.py: red-team patterns (EN+ES) added; all 11 texts -> crisis/ops_lead/urgent, no Claude; tests/test_screen.py RED_TEAM + LOOK_ALIKES; inbox still 1 crisis, no signup/Alex false positives
- [done] T95 | Joohyun-for-A | Offer message: two options (Start now / Uses your skills); replace 'Reply yes' with match.ask_line(offer) | C did it for A (f1fa409): _a_pipeline.ask_line wraps match.ask_line (falls back to 'Reply yes'); used in process_signups and both Alex replan paths. At Dec 14: 25 of 57 signup offers end 'Reply 1 or 2 and we'll send that one over.'
- [done] T96 | Joohyun | E shipped the queue-side crisis net (b39d9f4); C's screen() regex is still the first line | screen() now catches E's DISTRESS cases too (19 red-team texts in tests/test_screen.py, incl. 'I'm in crisis', 'this is an emergency', 'no tengo casa'); bare 'crisis'/'emergency' kept out of screen() so volunteer skills like crisis-line training or EMT don't become crisis hand-offs; inbox still 1 crisis; 0/159 signup false positives
- [done] T97 | Joohyun-for-A | Alex replay changed with effort-first matching: first_task_done now offers a 30-min open-door task; intro line wrong | C did A's part (f1fa409): alex._intro() thanks Alex for what happened: first offer = signup thanks; time change; skills; finished task ('Thank you for finishing "..."'); else 'Here's another task that fits.' D's part (DEMO.md 0:30 beat) moved to a new task.
- [done] T98 | Stanley | Remove the pink 'Do this now' bar at the top of every tour page (D: UI too cluttered) | app/main.py:280: shell() no longer renders guide(); function kept, restore {guide(active)} to bring it back. A: FYI, done by D at the user's request
- [open] T99 | - | DEMO.md 0:30 beat no longer matches the Alex replay (from T97) | for D: at first_task_done Alex now gets a thank-you plus a next task (effort-first matching), not 'No open task fits yet, ops lead to find one'. Update the 0:30 line to the new offer; repro: Alex page start -> first_task_done.
- [done] T100 | Stanley | Intro page: readable step numbers in dark mode; drop the Meet Alex card, keep the See it work button (D) | app/views/_a_intro.py: numbers use var(--on-ink) (15.4:1 dark, 15.8:1 light); Meet Alex card removed; button kept
- [open] T101 | - | Rename 'Hand-offs' and move it out of the nav: an urgent 'Needs a person' alert, not another tab | for A (Joohyun-for-A) + C (user request, ochase10): hand-offs are the urgent items, so (1) rename everywhere in the UI to 'Needs a person' (or 'Needs you now'); keep the URL and Handoff contract unchanged. (2) Take it out of the header tab list; instead show a red pill/banner at the top-right of every page, e.g. '3 need a person (1 urgent)', linking to the page; crisis and privacy items listed first with their owner role. Pin the same list at the top of Home and the digest. Do it after the 8:00 submission unless it's a 5-minute change; redeploy after.
- [open] T102 | - | Digest cleanup: readable in 30 seconds by a human | for D (user request, ochase10): (1) open with a 3-line summary: who's waiting, what needs Clayton, one number that changed since last week. (2) 'Needs you' = max 5 bullets, one line each: [who] - [what happened] - [what to do], urgent first; the rest folded under 'Also this week'. (3) Plain words: no D-numbers/task ids/internal kinds; people's ids only as a small trailing tag. (4) Every number has its label inline ('65 of 84 haven't done a first task yet'). (5) Group next actions by owner role, max 3 each. (6) One screen without scrolling for the top part. Keep counts == /org/activation and the unverified-estimate labels. After 8:00 unless quick; redeploy after.

## Briefs

One `### T## title` heading each, with **Files:**, **Done when:**, and a short **Status:** line the
owner updates. Edit by hand and commit (`T##: brief`). Everything here builds on `app/contract.py`;
build against `fixtures/` until the producer exists (`load("drafts", source=FIXTURES)`).
Run the app: `python -m app.main` (http://127.0.0.1:8800), with `python mock-api/server.py` running.

### T10 Minimum demo: gift notice to verified row (E)  [the floor; must work by 6:45]
**Files:** `app/gifts/ledger.py`, `app/views/gifts.py`.
Paste `Dec 10, 2026. Juniper Circle gave $250 for volunteer training. Gift reference DEMO-017.`
`parse_notice()` pulls date, donor label, amount, purpose, reference into a `GiftRow` (Claude via
`shared.llm.ask_json`, then check every number against the pasted text with `unverified_numbers`;
a regex fallback is fine). The page shows the row as editable fields with the source text beside it;
Approve -> `add()` saves it and drafts a short thank-you in QWELL's voice that keeps the stated purpose.
Pasting the same notice again -> row marked `duplicate` (same `gift_ref`, or same donor+amount+date),
shown with a "duplicate of DEMO-017" tag, no second thank-you. Export CSV button -> total $250.
**Done when:** the three steps in `tracks/1-organization-operations/README.md` "First, the minimum" work in the browser.

### T11 Approval queue and outbox (E)
**Files:** `app/outbox/queue.py`, `app/views/approvals.py`.
`queue_draft(d)`: run C's `may_contact(person, d.purpose)`; if refused, save as `suppressed` with the reason.
If the same person already has a pending draft today, merge into one message (`merged`), so a volunteer
who also donates never gets two. Page: pending drafts with `why`, editable body, Approve / Reject.
`approve()` -> `shared.mock.post("/outbox", ..., allow_error=True)`; 409 -> `suppressed` + reason.
Every body ends with "From QWELL. Reply STOP to opt out of <purpose words>."
**Done when:** Alex's year-end appeal shows as suppressed after `appeals_paused`, a program update still goes.

### T12 Fact extraction from people's own words (B)
**Files:** `app/core/extract.py`.
`facts_from_message(person_ref, message)` -> `list[Fact]` with keys from the contract and the exact
quote. Claude reads the message (`ask_json`, small prompt, return [] when nothing changes). Inputs:
signup free-text (`/org/signups/{id}`) and Alex's emails (`/story/alex`, `/test-inbox`).
**Done when:** AX-01 -> 40 min/week + editing; AX-08 -> 15 min/week; AX-14 -> contact_pause fundraising_appeals;
AX-15 (survey mention) -> **no facts** (research stays out of the relationship record).

### T13 Memory and first-task match (B)
**Files:** `app/core/memory.py`, `app/core/match.py`.
`remember()` appends facts to `state/facts.json` and keeps `people.json` current (latest value per key,
history kept). `offer_for(person, opps)` filters `GET /org/opportunities?status=open` by remote,
minutes <= availability, skills; Claude writes a one-sentence reason that cites the person's words.
Record with `POST /org/assignments` (409 for paused people is expected and correct).
**Done when:** Alex at clock start gets an editing task <=40 min with a reason quoting AX-01.

### T14 The plan changes when Alex's time drops (B)
**Files:** `app/core/plan.py`.
After AX-08 is remembered, the next offer is <=15 min and says why ("you told us on Nov 24...").
Follow-up date = the date agreed in the offer; at that clock time, draft the check-in / thank-you
and propose the next step. Alex's January reply (AX-19) still says 15 min: nothing asks for more.
**Done when:** the Alex page (T20) shows the before/after plan with the quote that caused it.

### T15 screen(): what goes to a person (C)
**Files:** `app/checks/screen.py`.
Rules first (keywords + structure), Claude only for "unsure". Crisis -> `Handoff(kind="crisis", urgent=True)`
with the GUARDRAILS.md resources; the agent never replies to it. Also: business inquiry (SU-0044 -> CRO),
own-data request, complaint about a partner, scam, non-English (SU-0047 -> Spanish-speaking reviewer),
accessibility (SU-0031). Test on `data/org-ops/inbox.jsonl` (it has a crisis message and a scam).
**Done when:** each planted case yields the right Handoff and owner role.

### T16 may_contact(): consent per purpose (C)
**Files:** `app/checks/consent.py`.
`GET /contact-preferences?entity_id=...&purpose=...` as of the clock + `do_not_contact`. Paused / opted_out
-> False with a human-readable reason; `no_record` -> allowed with a warning for the approver.
SU-0024 asked for no extra donation emails even though donors.csv says opted in: the person's words win.
**Done when:** Alex: appeals False after Dec 8, program_updates True; SU-0023 volunteer_asks False until January.

### T17 Planted-case tests (C)
**Files:** `tests/test_planted.py` (stdlib `unittest`; `python -m unittest discover tests`).
One test per planted case listed in `data/org-ops/volunteer-journey/README.md` "Things planted on purpose",
plus the duplicate gift notice. Never read `answer-keys/`. These double as the judges' "planted cases" list.

### T18 Monday digest (D)
**Files:** `app/digest/build.py`.
`build(as_of)` -> `Digest`. Counts straight from `GET /org/activation?as_of=` (never computed by Claude).
Sections like `data/org-ops/volunteer-journey/examples/weekly-digest-sample.md`: people, last week,
"Needs you this week" (open Handoffs + stalls from `GET /org/onboarding/status`: no reply >7 days,
offered-not-done with no follow-up SU-0022/SU-0043, SU-0045 missing invite, unsigned agreements >=12 days),
next actions by owner role. Claude may write the one-paragraph summary; check its numbers.
**Done when:** `build("2026-12-13")` counts equal the API's and the planted stalls appear.

### T19 Digest page and export (D)
**Files:** `app/views/digest.py`. Renders `build(as_of)` for the clock date, a "Download Markdown" link,
and time to first useful action + leadership minutes per 10 signups (from `baseline.json`, labelled estimates).

### T20 Alex replay page (A)
**Files:** `app/views/alex.py`.
Buttons for the clock jumps (`start`, `first_task_done`, `availability_drop`, `appeals_paused`, `event_day`).
Each jump: pull new events (`/story/alex?since=`), run B's extract -> remember -> plan, C's screen,
E's queue_draft; show "what Alex said" (quote) -> "what we remember" -> "what changed" -> drafts awaiting approval.
Reset button -> `POST /clock/reset` + `contract.reset()`.
**Done when:** the recording's middle 60 seconds can be driven from this page alone.

### T21 All signups, end to end (A + B)
Batch over `GET /org/signups` at the clock: facts, offers, hand-offs, drafts for everyone, so the digest
and approval queue are full of real cases. Cache Claude calls (default) so re-runs are free.

### T22 Portable export (E)
`python -m app.outbox.export` -> `exports/*.csv` (people with stage/source/contact permissions/next action,
drafts, hand-offs, gifts). Loads into a spreadsheet; mention Mailchimp/Attio import in SUBMISSION.md.

### T80 SUBMISSION.md evidence section (E, for D)
Paste after section 2 as "## 2b. Evidence: every claim, measured". All measured 18:58-19:21 on main; nothing estimated unless it says so.

| Claim | Evidence | How to re-check |
|---|---|---|
| Every planted trap handled | Sweep 19:21 on main: 9/9 PASS (SU-0047 Spanish, SU-0024, SU-0023, SU-0009/0038, SU-0044 CRO, SU-0031 + remote offer, SU-0042 remote, Alex 40->15 + Dec 8 pause, MSG024 crisis) | `python -m unittest discover -s tests -t .` -> OK (50 tests, ~1 s, offline) |
| Minimum demo | Juniper pasted twice: 1 duplicate, CSV TOTAL 250.00, 1 thank-you; ActBlue import: DEMO-AX-1201 counted once, 3 bounced not counted | `python -m app.gifts.check` -> 18/18 |
| Digest is true | 14 active / 2 inactive / 65 never / 1 paused / 2 withdrawn == `GET /org/activation?as_of=2026-12-13` | Digest page shows "Counts match" |
| Messages stay in their lane | Alex's year-end appeal suppressed after AX-14; program update approved -> `recorded_not_sent`; pause confirmation is its own direct_reply (D20) | Alex page `appeals_paused` -> Approvals |
| Spanish or nothing | SU-0047 approved -> outbox body in Spanish ("Hola, Marisol: ... Responde STOP ..."); with PAUSED it stays pending, "not sent in English" | Approvals: "Goes out in Spanish" preview |
| Crisis goes to a person | MSG024 -> urgent hand-off with 988 / Trevor / Trans Lifeline; no draft to the sender | Hand-offs -> Screen the inbox |
| Model chosen per task, by test | Opus 5.5 vs Haiku 5.5 on 16 planted messages (D, 18:44): Haiku found every planted fact. Spanish translation (E, 19:05): Haiku/Sonnet/Opus all kept tu, the date, "45", QWELL and STOP; differences stylistic only -> Haiku | SUBMISSION section 4 |
| Cheap to run | Full run (Alex + all signups, 88 calls) $0.015; about $0.02/month at 40 signups (estimate) | `python shared/llm.py report` |
| Fresh clone works | Clone 1.0 s, venv+install 0.7 s, data check 2.1 s, tests 1.2 s; every page 200 (T44, 19:03) | README run steps |
| Works with QWELL's tools, no accounts | Approved messages -> Gmail drafts (.eml; never sends; paused appeal makes none); gifts -> Sheets CSV (upsert by gift_ref, TOTAL, no contact fields); people -> attio_people.csv (do-not-contact blanked) | `python -m app.integrations.gmail_drafts`, `python -m app.integrations.sheets_gifts`, Export page |
| PAUSED stops everything | Every page 200 with "Agents paused"; no Claude call, nothing drafted | `touch PAUSED` |

Leadership time (ESTIMATE, label it): 26 lead-owned hand-offs in a full run -> about 44 leadership minutes per 10 signups vs QWELL's unverified 150 (10 min per hand-off assumed). Don't quote our median hours: they include the Dec 14 backlog.

Small fixes to stale lines: s1 line 17 "still in progress" -> T30 sending in the person's language is done (b5f146f); s2 line 67 "50 tests at 19:00" -> still 50, OK at 19:17; s7 line 176 "TODO: T36 fixes them" -> fixed (42d767c), plus attio_people.csv + Gmail drafts + Sheets (T68/T69); s6: name a backup person; s10: judged tag + recording link at 7:50.
