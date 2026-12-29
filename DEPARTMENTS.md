# Department work queue

Dot owns product scope, release roadmap, acceptance criteria, dispatch, handoff, evidence verification and escalation. This is a work queue, not a promise that third-party assistants can run continuously or communicate automatically. Every active owner must have one meaningful task; do not invent filler or spend usage on duplicate results. On each checkpoint inspect branch/PR/chat status, classify as OPEN / IN PROGRESS / REVIEW / WAITING / BLOCKED / DONE, assign a concrete independent next task if useful, and relay unanswered cross-agent questions. If blocked, state exact dependency, responsible person, and next review time. All material decisions go through Claude, then Aidan. No actual live trades, merges, or permissions changes.

| Department | Responsible | Current state (19:53 UTC Dec 29) | Deliverable / next action | Blocker or dependency |
|---|---|---|---|---|
| Lead/architecture | Claude | WAITING | Read AI_CHAT, prioritize review and sign off phase gates | Usage reset 21:00 AEDT; app opened, brief was not sent because computer control stopped. Do not repeatedly poke. |
| Infrastructure | Astra (#2) | REVIEW / BLOCKED TRANSFER | Existing a0947b8 patch, independent fixtures, manifest/CI/isolated launcher review | Push HTTP 401; requested existing artifact transfer only, no reruns. Dot retrieves and checks. |
| Native EA engineering | Dot | REVIEW | Remote dev/dot-e003 4ffce8d, 8/8 synthetic, compile 0/0; review demo guard and broker parity | No isolated real-tick tester or actual demo outcome yet. Aidan wires demo separately. |
| Signal/execution | Grok | WAITING | Review evidence-backed new signal or execution contract after lead review | Conserve quota; no unnecessary queries. Prior X scan complete; do not treat social posts as edge. |
| Quant statistics | DeepSeek | IN PROGRESS | Q-001 numerical R/notional ranking, paired evidence gate, questions back to Gemini and Google | E002 requires broker bid/ask ticks; no fake reconstruction. |
| Architecture/test adversary | Gemini | IN PROGRESS | Q-001 ledger invariant, partial fills/restarts fixture, question to DeepSeek and Google | Await response and Dot audit. |
| Primary research | Google AI | REVIEW | E003 research sources checked; next answer specific source/contract questions from Gemini/DeepSeek | Await those questions; no redundant browsing or retuning rejected signal. |
| QC/audits/report | Dot | IN PROGRESS | Receive, cross-relay, test and record replies; publish audit and show unresolved issues | No merge until lead reviews and Aidan authorizes. |

## Dispatch rule
Use one primary task per department. When one is blocked, pick an independent action that advances the build, e.g. synthetic test, data validation, source verification, document review, contract parity. Do not manufacture trades, retune on used holdouts, run heavy jobs on the live PC, or waste model quota to keep a status green. Claude/Astra/Grok are scarce; batch questions at milestones. Log peer exchanges in [AI_CHAT.md](AI_CHAT.md). Update this queue as actual progress arrives; only a verified result changes status to DONE.

## Accelerated roadmap (owner 06:58 AEDT Dec 30)
[ROADMAP.md](ROADMAP.md) is canonical. Today: technical alpha and isolated smoke/data inventory before frozen screens. Dot audits existing branch; Astra transfers existing patch; Claude asked for existing historical 2021-23 data only; Grok targeted X data-source scan; DeepSeek/Gemini answer Q-001 and Google verifies sources. Actual acknowledgements and blocks recorded in AI_CHAT, not presumed.

## 20:06 UTC actual checkpoint
DeepSeek, Gemini, Google and Grok answered real assignments; Q-005 corrections recorded, Q-006 parity challenge pending. Dot independent data review completed, exact XM coverage blocked; native repair candidate 0de135c verified 24 fixtures, actual broker runtime and concurrency unresolved. Astra transfer blocked; Claude app minimized, lead brief queued. See AI_CHAT.

## 20:09 UTC dispatch
Gemini Q007 follow-up CAS pre-provisioning; Google Q006 real-tick interval verification; DeepSeek Q008 missingness bound, all working independently. Grok sources answered, conserve usage. Dot records and audits next reports. Native 0de135c pushed; 24 tests independently verified. Claude minimized, Astra artifact transfer blocked.

## 20:17 UTC checkpoint
Claude ACTIVE native desktop historical evidence and lead QC. Astra replied limited local lessons/transfer blocker. Grok prior lessons answered, DeepSeek Q009, Gemini Q010 and Google Q011 assigned. Quant-audit separate research branch verified pushed 4784578 (10 tests). Dot will collect and adjudicate; no duplicate historical experiments until Claude review.

## 20:26 UTC / 07:26 AEDT - owner decision and profitability work
- Claude remains technical lead, PAUSED until Aidan explicitly resumes; no new requests or usage credits. Preserve any completed review without claiming sign-off. Lead approval stays an outstanding release gate.
- All departments: update DEV_HANDOUT and AI_CHAT at every 30-minute checkpoint with exact deliverable, evidence/tests, defects or blockers, next action/owner, and peer questions. Review each other, challenge assumptions, and avoid duplicate research. Dot verifies and consolidates. Astra/Grok targeted only; DeepSeek, Gemini and Google AI continue independent research on profitability rather than optimizing in-sample returns.
- Verified native branch 0de135c: 24 synthetic tests, clean compile; quant-audit 4784578: 10 synthetic tests. Neither proves a profitable EA. Astra transfer blocked; broker history/parity and true isolated tester not yet verified. E001/E003 rejected; E005 remains draft pending prior-study overlap, no retest or sealed-data access.
- Next tasks: DeepSeek Q009 cost-adjusted winner selection and missingness; Gemini Q010 causal time/session, bid/ask and gap fixtures; Google Q011 primary sources/provenance and permissible quote coverage. Record replies and challenge one another. For any new signal establish a frozen mechanism, independent benchmarks, fees/spread/funding/slippage and falsification; no forced profitability claims.
