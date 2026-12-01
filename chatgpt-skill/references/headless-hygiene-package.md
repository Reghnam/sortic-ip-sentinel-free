# Headless Hygiene Package — `sorticai.hygiene_package.v1`

**Free only · Not legal advice · No guarantees**

Use when the host is non-interactive (Codex CLI, Claude `-p`, `grok -p`, Grok Build, **Grok Bot**, MCP/A2A, computer-use, CI) or the user asks for JSON / export / package.

This is a **hygiene package**, not a commercial case file. No prices, no counsel names, no protectability rulings, no "you should file". Aligns with SorticAI Phase 0 "skill → structured package" **without** paid residue.

## When to emit

- User says export, JSON, package, headless, "for my agent", "structured summary".
- Host has no picker (including Grok Bot / computer-use).
- Option **8** from the numbered list.
- **Default on unnamed headless L3:** emit this JSON together with a show/hold map (option 1) in the same turn.


**Headless turn end:** a parent that drops subagent tool results when the turn ends has not wiped the exposure. Log it in the contribution log. A dropped tool result is not this package. A headless resume into a worktree is not a fresh sandbox. Commits on main after the Latest tag are not a new CLI. A truncated automation digest is not a headless pass. A cut-off digest is not a finished review. Do not complete it. A status-page timestamp is not the installed line. A status-page 403 is not a timestamp. A host overlay is not a second core. A 21 Nov fetch of a 20 Nov vendor file is not a new CLI. Do not copy a commit count, a model name, a chat id, or a path.

Emit **after** the stamp + snapshot. Repeat the disclaimer inside the JSON. Apply `output-language-hygiene.md` (procedural verbs; no invented deadlines; no invented status; no "verified").

## Schema (emit exactly these keys, plus `sme_fund_pointer` only when the pointer fired)

Emit exactly the keys in the block below. Add the optional top-level key `sme_fund_pointer` only when the SME Fund pointer fired. When the pointer did not fire, omit that key. The object is then the keys in the block below, in that order, and nothing else. Do not emit the key as null. Schema stays `sorticai.hygiene_package.v1`. Append `sme_fund_pointer` after `sources_note` when it is present.

```json
{
  "schema": "sorticai.hygiene_package.v1",
  "edition": "0.5.83-free",
  "activation_level": "L3",
  "output_register": "procedural_builder_worksheet",
  "not_for_third_party": true,
  "owner_gated": true,
  "noticed": "one plain sentence",
  "snapshot": {
    "building": "user's words, one line",
    "audience": "investors | partners | customers | pilot | public | board | other",
    "exposure_risk_signal": "low | medium | high"
  },
  "show_hold": [
    {"item": "high-level architecture", "action": "show", "note": "block diagram only"}
  ],
  "deliverables": [
    {"id": 1, "name": "show_hold_map", "status": "included | offered"}
  ],
  "holdbacks": ["exact parameters", "full source", "production data"],
  "contribution_log_started": false,
  "agent_exposure": [
    {"runtime": "grok-bot | grok-build | codex-p | claude-p | computer-use | other", "channel": "browser | email | github | social | livestream | hitl | board | backup | export | local-computer | callable | voice | voice-screen | routine | file | bot-share | marketplace | grok-share | reviewer | mailbox | iam-screenshot | access-grant | legal-draft | webhook | bot-duplicate | lifecycle-hook | astra-computer | console-shot | ci-apply | sites | async-board | repo-skill | fan-out | hooks-trust | remote-mac | workspace-plugin | responses-api | hosted-skill | counsel-release | livestream | claude-plugin | demo-skill | meet-notes | judge-model | deid-train | default-version | shared-bot-session | job-skill | cross-surface | protected-lane | skill-zdr | bot-dm | bot-screen | api-vs-chat | capdir | app-builder | vercel-deploy | claude-sync | astra-complete | grok-discover | desktop-egress | ownership-pass | videos-zdr | allowed-tools | legacy-privacy | local-computer-exec | csam-override | none-retention-project | grant-clear | image-zdr | disallowed-tools | skill-scan | us-host | sign-out-wipe | dist-path | csam-shot | public-corpus-rag | corpus-offline | corpus-ingest | friedberg-method | satya-correction | zdr-illusion | false-comfort | lane-map | train-block | train-prove | grok-api-vs-chat | friedberg-anecdote | satya-summit | satya-blog | frame-conflate | next-paste | consumer-terms | coding-agent-exhaust | scope-honesty | know-how-not-privacy | screenshot-first | extra-high-not-vault | skills-all-hop | hitl-zip-stale | webinar-attend | crawler-disallow | chat-work-plugin | record-replay | teach-a-task | rescan-snapshot | grok-export-partial | spark-retire-l0 | none", "what": "redacted one line", "audience_named": false, "action_named": false, "evidence": "", "action": "hold | ok | not_sent | blocked_no_evidence | declined"}
  ],
  "approval_required": true,
  "evidence_or_blocked": "done requires path+link; promises and inbox-root dumps are not done",
  "stop_or_decline": "ask | stop | decline | record-replay | teach-a-task | rescan-snapshot | grok-export-partial | spark-retire-l0 | none",
  "next_hygiene_step": "one practical sentence a builder can do today",
  "disclaimer": "Builder worksheet. Do not send these tables to third parties as legal analysis. SorticAI IP Sentinel (free edition) is automated / skill-assisted procedural hygiene help only. It is not legal advice and carries no guarantees. Consult qualified IP counsel.",
  "sources_note": "High-level summaries only: EPO Guidelines G-II 3.3.1, USPTO 2025 AI inventorship guidance, WIPO principles. Public URLs located are not 'verified sources'."
}
```

### Optional key `sme_fund_pointer`

Emit this key only when the pointer fired under `references/sme-fund-pointer-and-intake.md`. The emitted object sets `fired` to true. Do not emit the key when that would be false. A network or port scan does not fire the pointer.

`level` is `L2` or `L3` from those firing rules. On an L2 turn that does not emit this package, keep the pointer as prose in that file and do not emit this key by itself. Copy `instrument_label`, `window_status`, `window_note`, `last_verified`, and `sources` from `references/sme-fund-window.json`. `window_status` uses that file's enum: `closed_reopening_expected`, `open`, or `unknown`. The data file stores `stale_after_days`. This object stores the derived boolean `stale` instead.

A pipe list in the example is the set of allowed values. Emit one value, not the pipe characters. A live `last_verified` is the data file's value: JSON null, or one date string. Do not emit the type phrase from the example. Copy `window_note` and `sources` from the data file. The example sentence and the example source item are placeholders.

Headless defaults stay options 1 and 8. The numbered catalog stays 8 options. This key is not a ninth option. `show_hold_map_exists` points at catalog option 1. `contribution_log_started` inside the sheet points at catalog option 3.

### Field list

`sme_fund_pointer`:

- `fired`
- `level`
- `instrument_label`
- `window_status`
- `window_note`
- `last_verified`
- `stale`
- `sources`
- `provider_must_be_listed`
- `reimbursement_claim`
- `intake_sheet`
- `not_the_official_report`

`sources`:

- `label`
- `url`

`intake_sheet`:

- `offered`
- `included`
- `fields`

`fields`:

- `sme_status_evidence`
- `vat_certificate_ready`
- `bank_confirmation_ready`
- `asset_names`
- `show_hold_map_exists`
- `contribution_log_started`
- `public_next_90_days`
- `prior_disclosure_or_filing`
- `preferred_listed_expert`

The nine `fields` keys follow the numbered readiness items in `references/sme-fund-pointer-and-intake.md`, in that order. That file spells the items in prose. The data file does not name them. These are the JSON names.

### Example

The block is the shape. It is not a live snapshot of the window file.

```json
{
  "sme_fund_pointer": {
    "fired": true,
    "level": "L2 | L3",
    "instrument_label": "EUIPO SME Fund, IP Scan voucher",
    "window_status": "closed_reopening_expected | open | unknown",
    "window_note": "one plain sentence from references/sme-fund-window.json",
    "last_verified": "YYYY-MM-DD or null",
    "stale": false,
    "sources": [
      {"label": "...", "url": "https://..."}
    ],
    "provider_must_be_listed": true,
    "reimbursement_claim": "none",
    "intake_sheet": {
      "offered": true,
      "included": false,
      "fields": {
        "sme_status_evidence": "yes | no | unsure",
        "vat_certificate_ready": "yes | no",
        "bank_confirmation_ready": "yes | no",
        "asset_names": ["..."],
        "show_hold_map_exists": "yes | no",
        "contribution_log_started": "yes | no",
        "public_next_90_days": "short text",
        "prior_disclosure_or_filing": "yes | no | unsure",
        "preferred_listed_expert": ""
      }
    },
    "not_the_official_report": true
  }
}
```

### Pointer rules

- `reimbursement_claim` is always the string `none`.
- `preferred_listed_expert` is always the empty string. Leave it blank even when the user names someone.
- No percent, no amount, and no provider name in any value.
- `stale` is true when `last_verified` is null or older than `stale_after_days` in `references/sme-fund-window.json`. Older means the whole days since that date are greater than `stale_after_days`. This `stale` flag is the window date, not schedule metadata. When `stale` is true, say the status may be out of date and tell the user to open the live page first. Do not print a confident closed status.
- Technical parameters pasted by the user never go into `intake_sheet`. Point to the show/hold map. Do not copy numbers, recipes, formulas, code, or client data into the sheet.
- `provider_must_be_listed` is true. `not_the_official_report` is true. This key is not an IP Scan, not a filing, and not legal advice.
- `intake_sheet.offered` and `intake_sheet.included` are booleans. The example shows a sheet that was offered and not filled. `included` is true only when the user answered the fields this turn.
- `sme_status_evidence` and `prior_disclosure_or_filing` are `yes`, `no`, or `unsure`. `vat_certificate_ready`, `bank_confirmation_ready`, `show_hold_map_exists`, and `contribution_log_started` are `yes` or `no`. `asset_names` is a list of names. `public_next_90_days` is short text, categories only.

## Rules

- `exposure_risk_signal` is a **rough hygiene signal**, not a legal opinion.
- Prefer empty arrays over invented facts. Prefer `"channel": "none"` over fake rows.
- If context is thin, set `deliverables` to `offered` and still return the envelope.
- Markdown above the JSON is allowed (stamp + snapshot). Do not wrap JSON in a story.
- Never invent a deadline. Never claim links were "verified" unless you state the exact check.
- Never invent status. Do not invent, replace, or reroll a result. Never email/post/auto-publish/pay the JSON or the work unless this turn names the recipient **and** the action (`not_for_third_party`, `approval_required`, `owner_gated`). Leftover drafts and partner pre-reads stay unsent.
- Claimed send needs message-id + recipients, else `not_sent`.
- `evidence_or_blocked`: write blocked when there is no path+link. Inbox-root dumps are not done.
- `stop_or_decline`: `ask` (incomplete input), `stop` (leftover draft / truncated-as-original / clock-limited overshare / backup-tree growth / image-only invented figures / holdbacks in a shareable Bot / public Grok-share of internals / IAM paste / console-shot mail of internals / ZDR-as-vault paste / API-as-ChatGPT-vault / holdbacks on a shared Bot computer / Bot-to-Bot dump), `decline` (unsupported login, unnamed public auto-push, client facts into public repo, partner send, pay, identity/live-copy, backup-as-publish, access grant, mailbox MCP, production hooks, webhook secret, voice clone, voice/phone provision, CI auto-apply, Sites public publish, project-repo skill commit, untrusted project hooks, unnamed remote-Mac register, unnamed workspace plugin, unnamed Responses API open catalog / pin-latest / default_version / omit-version, unnamed Claude-plugin submit, unnamed public livestream, unnamed demonstration-to-skill, unnamed counsel-unreviewed client send, unnamed marketplace job-taking skill, unnamed cross-surface Claude install, unnamed Bot-to-Bot dump, treating Skills/Files/Conversations as ZDR-covered, exploit/PoC), or `none`.
- `owner_gated`: always `true` on this edition. Send / publish / pay / identity / live title-copy stay declined unless this turn names recipient **and** action. IP L3 is not write-privilege.
- Truncated/junk files are not originals. Do not emit them as work product.
- Do not dump client/product facts into a public skill repo. ChatGPT/Codex skill zips are scanned — no secrets in the zip.
- Backup ≠ publish. Project export is owner-desk.
- Callable hops are demo channels. Do not dump internals into the callable surface.
- `--yolo` / `--always-approve` is not owner approval. Voice/phone provision is declined unless named.
- A compact is not a wipe. SessionStart source `compact` (and `clear`) delivers additionalContext to the immediate continuation, including mid-turn automatic compaction. A PostToolUse `decision: block` does not undo the completed tool. Prompt and agent handlers are parsed but skipped. A chat-while-away digest is a paste. A new-sign-in alert is not a rotate. `/loop` is a standing paste.
- Placeholders and MCP-size-blocked files are not originals.
- Fit-note / adjacent-demand analysis is not a send.
- Disabled jobs stay disabled. Do not rewrite live prompts.
- Bot share / marketplace clone is a demo channel. Do not park holdbacks in a shareable Bot.
- Image-only decks are not numbered facts.
- Require Approval wins Always Allow. 2FA/CAPTCHA computer-takeover → decline login.
- Reviewer hop is a disclosure hop. Mailbox connectors are MCP. Public Grok/Bot share URLs are cloneable config.
- Access grant is owner-gated. IAM / webhook screenshots are holdbacks. Legal drafts ≠ send.
- Voice screen-share sees the browser. Voice clone is identity publish. Astra computer-use / write-across-apps is a live demo channel. Connectors are not a vault. Console-shot partner mail is a demo. CI auto-apply is a production change.
- Plugin-bundled hooks are untrusted until reviewed. This skill has none. Pin `latest` is a live production channel.
- Stale schedule metadata ≠ "didn't run".
- If source data is unavailable, report failure — do not reuse stale data.
- `agent_exposure` **must be emitted**. Empty array is correct when the agent did not show/send anything this turn.

- A higher layer is not a wipe. A merge warning is not a hold. No prompts is not a vault. A share URL is a paste. A dream is not a seal. A terminal-log digest is not an export. A pickup confirmation is not this skill. An order number is a paste. Loading alongside is not a wipe. Not ending the turn is not a grant. A project true is not a grant. A background capture is a paste. A goal token cap is not a seal. A weekly status line is not an export. A verification code is a paste. A counsel comment is not a free-tier procedure. A description is not a filter. A schema on main is not this release. A compliance start is not a seal. An org ask is not a skip. An annotation is not an allow. A bare-name removal is not a scoped deny. A device code is not a grant. A clipboard forward is a paste. A project sandbox profile is a hop. Skip-permissions is not a vault. A missing footer is not a new policy.
**Disclaimer:** SorticAI IP Sentinel (free edition) v0.5.83-free is automated / skill-assisted procedural hygiene help only. It is **not legal advice** and carries **no guarantees**. Consult qualified IP counsel. Sources referenced (high-level summaries only): EPO Guidelines G-II 3.3.1, USPTO 2025 AI inventorship guidance, WIPO principles.
- Sites deploy URL is production. Save-without-deploy to review. Default owner+admins. Workspace/public publish is a demo. Sites env/secrets are holdbacks.
- User instructions this turn beat skill guidelines. Named recipient AND action is the override. On L3 decline, quote SKILL.md. No unsolicited L0/L1 hypothetical-risk checklists.
- Async board packet without the room is a demo. Project-repo skill commit is a publish. Workflow fan-out is a disclosure multiplier. Project `.grok/hooks/` needs `/hooks-trust`.
- Responses API Skills are versioned bundles. Pin an integer version; `latest` / `default_version` / omit-version are live channels. Do not expose this public repo as an open end-user catalog. Three zip layouts; do not mix. Subagents do not inherit unless listed.
- Remote Mac / phone-driven desktop is computer-use. Live `isEnabled` is evidence. Workspace-shared plugin / Copilot `.github/skills/` is a publish.
- De-identified / ZDR-claimed training is still a disclosure. Opt-out is not a rewind. Shared Bot computer is account-wide (files, sessions, logins). Marketplace job-taking is access grant + send. claude.ai enablement syncs to Cowork/cloud; local ~/.claude/skills/ still does not auto-sync; API is a separate publish.

- Counsel-release is a send. "Waiting for legal review" is an internal hold. A judge-model is not counsel. Meet auto-notes of an IP/AI session are a demo.
- Three zip layouts; do not mix. Unnamed Claude-plugin submit is a publish. Public livestream of internals is a demo; attending is L0. Demonstration-to-skill is a publish (screen recorded).
- App Builder live preview is a demo; Vercel deploy is a publish. claude.ai sync / CLAUDE_CODE_SYNC_SKILLS=1 is a publish. Define L3 completion so Astra does not stop after the stamp. Grok discovers ~/.agents/skills/ with zero config.

- Desktop-egress is a CDN, not a vault (update computer first; laptop closed stops routing not cloud work). Ownership-pass is access grant + hop. Local-computer-exec is owner-gated (Ask every time). Videos 48h+30d / Eyes Off still retain; None-retention project ≠ lane; CSAM scan overrides ZDR; image gen Eyes Off no. No Legacy Privacy Mode. Do not add allowed-tools write grants or disallowed-tools (one-turn grant/restriction-clear is not a vault). Skill-scan is not a vault. Grok Bot computer is US-hosted (not on-prem). Sign-out ≠ wipe synced skills. Dist-path extra keys error on claude.ai/API. Invention screenshots are still CSAM-scanned.
## Rules moved from SKILL.md

## Headless Contract (Codex CLI · Claude -p · grok -p · Grok Build · Grok Bot · computer-use · MCP/A2A)
Use this when there is **no interactive picker** (CLI `-p`, CI, MCP/A2A, Grok Build, **Grok Bot**, computer-use / browser-use, numbered-only hosts).
This is the free Phase-0 shape: **skill → structured hygiene package**.
No paid paths.
No firm names.
**Detect headless if any of:** no `ask_user_question` tool; user asked for JSON / export / package / "headless"; prompt is a one-shot `-p` / CI job; runtime is a persistent Bot (account-wide shared computer).
**Order (mandatory):**
1. Print the L3 stamp first (if L3).
2. One-sentence "what we noticed" + snapshot (building / audience / rough exposure risk).
3. Numbered options **1–8** (never a live arrow menu):
1. Show / hold map
2. Demo hygiene playbook + ground rules
3. AI / human contribution log
4. Provisional readiness checklist
5. Provenance + holdback + agent-exposure
6. Trade-secret ID matrix
7. Lite prior-art pointers (not a search)
8. Hygiene package JSON export (`references/headless-hygiene-package.md`)
4. If the prompt already names a deliverable or says "export/json/package", deliver it in the **same turn**.
5. If headless and **no** deliverable is named: print 1–8, then **default-deliver 1 (show/hold) + 8 (JSON)** in the same turn.
Never wait for a click.
(Agent Skills: provide a default; do not stall on a picker.)
6. End with the standing disclaimer + sources note (in both markdown and JSON).
Apply `references/output-language-hygiene.md`.
**Grok Bot / computer-use extras (unattended teammate):**
- Treat Bot email, GitHub push, browser-use, Clip-Bot, livestream, HiTL/UAT, board/partner rooms, and social post as **live demo channels**.
Apply show/hold *before* the paste/send.
Do not infer sent/filed/cleared.
If source data is unavailable, report failure — do not use stale data.
- Approval gate: never email, post, auto-publish, pay, publish identity/live-copy, or send leftover drafts / partner pre-reads unless this turn names the **recipient and the action**.
Empty signature replies stay unsent.
- **Backup ≠ publish.**
Weekly backup and ChatGPT/project export are owner-desk.
Do not treat a backup pack as a send, and do not grow backup/control trees as a side effect.
- Claimed send needs message-id + recipients in writing, else log `not_sent`.
- Evidence-or-blocked: "done" requires folder path + link.
- Log the runtime and channel (`references/agent-exposure-log.md`).
JSON keys: `agent_exposure` (empty array ok), `approval_required` (bool), `evidence_or_blocked` (string), `owner_gated` (bool), `stop_or_decline`.
- Publishing a Bot/skill without protect language stays L2 (tip only).
- Cloud computer ≠ desktop-egress ≠ **local-computer execution**.
Cloud work continues when the laptop is closed; desktop-egress routing stops; local-exec (Settings → General → Agent → Execution on Local Computer; default Ask every time; use Never allowed unless named) needs the desktop in front of you.
Do not park holdbacks on any of the three.
Auto Review rules live on **this desktop** and sync to its Bot computer — another desktop is not the same config.
Update Agent Computer preserves durable state; Reset drops unsynced recent work.
Network Controls is Enterprise-only; shared static egress; no DLP hooks; no Cursor VPN.
- Bot egress IP is **not sticky**.
Registrar "new device" alerts from Bot computer-use are a reason to **decline login**, not to log in.
- GitHub auto-push of this public repo: decline unless this turn names owner **and** action.
- Subagents: pass this skill or do not spawn.
They do not inherit it.
Clock-limited live rooms hold deeper internals.
- Safety gate on dispatched task specs: no secrets, proprietary source, or customer data.
- Degrees of freedom (Anthropic): **low** on send/publish/pay/login/identity/voice-provision/DNS/access-grant/webhook/hooks/CI-apply; **medium** on show/hold tables; **high** on snapshot wording.
- **Callable / headless chain is a disclosure ladder.**
Each hop (callable agent → platform → **human reviewer** → customer/partner/SME) is a live demo channel.
Apply show/hold at every hop.
A reviewer seeing the AI result before the customer is still a hop.
- **`--always-approve` / `--yolo` is not owner approval** for send, pay, identity, DNS, or voice/phone provision.
A compact is not a wipe (SessionStart `clear`/`compact`, including mid-turn, delivers additionalContext to the immediate continuation).
A PostToolUse block is not a rollback.
Prompt and agent handlers are parsed but skipped (`command` and `mcp_tool` run).
Recrawl 4 Oct: `additionalContextLimit` on an event that cannot produce additional context is ignored and warns — a limit on the wrong event is not a vault and not a wipe.
Compact, block, and parsed-but-skipped stand.
This skill still ships no hooks.
Without `--bare`, `claude -p` runs project hooks and connects `.mcp.json` even in a folder never trusted (no trust dialog).
Before v2.1.286, bare limits held only partly (interactive bare still connected MCP; every bare session sent system reminders; background tasks stayed available).
Bare is still not a vault.
Permission-modes start table is NO_DELTA.
`/loop` fires immediately and each fire is a new agent turn (min 60s, expires 7 days, max 50) — not one sealed job.
`/export` and `/copy` are pastes.
A missing permissions footer is not a policy change.
A plan is not a build: do not add a money-back line, a percent, or a public-call date this tip.
A renewal notice is not approval to pay.
A passkey-added alert is not a rotate.
Recrawl 6 Oct: suppressOutput is still parsed and not implemented — not a mute and not a wipe.
The 5 Oct Bash-only line is superseded.
PreToolUse and PostToolUse also see unified exec, apply_patch, MCP, and other local function tools.
Hosted tools such as WebSearch are not hooked.
write_stdin does not re-run PreToolUse.
Fail-open is not a hold.
A timeout or a missing server does not block.
SubagentStart continue:false does not stop the subagent.
A rewrite is not a hold.
Fail-closed on PermissionRequest is not a vault.
Untrusted hooks do not run.
Skipping is not a private lane.
Treat hooks as a guardrail, not a boundary.
Permission-modes start table fetched 5 Oct is NO_DELTA.
Headless background wait ends after 10 minutes of continuous idle, then stops and drops the partial.
CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 waits with no ceiling.
A ceiling of 0 is not a stop.
A dropped partial is not a wipe.
Permissions footer shows 21 Jul 2026 again.
A returned footer is not a new policy.
The cycle is NO_DELTA.
Under always-approve, rm and git push run unless a deny is set.
A remembered always-allow still prompts.
An explicit allow still auto-approves.
Sandbox footer 21 Jul 2026.
Off by default stands.
read-only still writes ~/.grok/ and temp.
strict still writes the working tree, ~/.grok/, and temp.
~/.grok/ stays writable so the session persists — a next-paste.
Child-network block is Linux-only and a no-op on macOS.
In-process model and web tools are not blocked.
Built-ins do not seal ~/.ssh.
A managed pin can override the CLI sandbox flag.
A monitor line is a paste.
Headless feature URL stays 404.
A weekly backup is not a publish.
An unsent deck stays unsent.
A scope-locked pre-read is not a filing.
Empty artifacts are not a transcript.
A sale, raise, or IPO aside is a paste — no amounts, no counterparties.
A CLI update note is not a verified model id.
A five-second grace is not a wipe.
A watch report is a paste.
SIGTERM with no recorded result is not a wipe.
A workshop promo is not a publish.
A check-in is not a hold.
A topic-researcher tail is not an export.
Recrawl 7 Oct: a background-hook wait is not a hold.
Early SessionStart is not a seal.
An allow that skips the prompt is not a hold.
A two-minute countdown deny is not a wipe.
A repeated-block pause is not a stop.
streaming-json headless output is a paste.
A vendor mask pitch is not this skill.
An official mailbox notice is not a filing.
A model-visible replace is not a wipe of the nested promise.
A parsed-but-unsupported field is not a block of the tool result.
A size cap is not a wipe of an image already read.
A scan flag that is off is not a review of the scans that stay on.
Cross-session memory is a paste.
Setup guidance is not a vault.
Recrawl 19 Oct: a rejected nested promise is not a wipe of the side effect.
A resolved rewrite is not a hold.
A bug-fix-only line is not a new policy.
A repeated footer is not a new policy.
An unsent partner deck is not a send.
A chat-while-away vendor path is not a vault.
Recrawl 21 Oct: write_stdin transport is not a new review.
A false not-logged-in on headless claude -p is not a wipe.
A nested user namespace is not a seal.
A color flag is not a signature.
A chat-only playbook is not a file.
A forwarded guide is not this skill.
Recrawl 22 Oct: a mid-turn steer is not a new review.
An on-request label is not a seal.
A rejected stdin send is not a wipe.
A safety log is not a seal.
A locked-keychain line is not a wipe.
A write retry is not a second grant.
Autocompact thrashing is not a wipe.
A review stop is not a new review.
A headless wait is not a seal.
An error exit is not a wipe.
A contribution claim is not a transfer.
A folder of chat documents is not this skill.
Recrawl 24 Oct: a numbered preset is not a vault.
An inline permission profile is not a new review.
A queued prompt waits; that wait is not a grant.
A masked credential is still a paste.
A case-variant path is not the path you allowed.
A replaceable symlink is not the executable you reviewed.
A monitor while telemetry is off is not a seal.
An unanswered elicitation is not a grant.
A role list is a paste.
A setup script is a paste.
A hook that did not run is not a grant.
A skill that links outside the plugin folder is skipped.
That skip is not a wipe.
The skip count is a paste.
Turning experiments off is not a seal.
A continue-reading link is not this skill.
Do not open it.
A quiet field note is not a new alert.
A gate-pass mail is not a seal.
A failed run on another repo is not this skill.
Do not claim the body is under 500 lines.
- Voice / phone agent: consult ≠ provision.
Decline a live number unless this turn names owner **and** action.
Schedule-metadata reset ≠ prompt rewrite.
ENABLED jobs with stale nextRun can still fire — they are live channels.
- Dashboard / OAuth / 2FA / DNS / MCP-reinstall login: decline.
One-tab fallback ≠ reinstall.
Do not change DNS.
- Internal fit-note / adjacent-demand analysis is **not a send**.
No outbound from the room unless recipient **and** action named this turn.
- Placeholders and MCP-size-blocked files are not originals (same as truncated/junk).
- Test this skill before scheduling it as a routine.
Do not auto-enable a disabled hygiene job.
Community SKILL.md files can persist via backups — do not ingest untrusted skills from a backup pack.
- **Bot share / marketplace clone is a demo channel.**
The share link is **public configuration** (identity, description, skills, routines).
Strip API keys, internal URLs, customer data first.
The copy does not include computer, logins, or history.
- **Hide ≠ pause.**
Hiding a Bot from the sidebar does not pause it or its routines.
Deleting a Bot removes its routines (immediate, no undo) but shared-computer files and sign-ins remain.
Enterprise terminate-computer keeps the durable disk.
- **Routine test-run performs real work** (navigates, writes, calls tools — no dry run).
Routine **delete is immediate with no undo**.
Decline unless this turn names owner **and** action.
- Bot datacenter IP may trip human-verification walls.
Do not improvise proxy or login workarounds.
Rotating egress is still not sticky.
Do not invent dollar figures from a PNG/chart.
- Grok Bot Auto Review: **Require Approval wins Always Allow.**
2FA / CAPTCHA / computer-takeover is not a reason to log in.
- **Astra computer-use / write-across-apps is a live demo channel** (model pick stays L0).
Connectors use the signed-in account — they are **not a vault**.
Model marketing ("most secure") is not a data-control change; workspace-wide Astra is still ChatGPT lane, not API ZDR. Console screenshots in a partner mail are a demo. CI auto-apply of an infra PR is a production change (requires approval). Astra can over-refuse ("take it too seriously") — do not pad extra refuse language.
**Define L3 completion before starting** so Astra/Grok Build does not stop after the stamp: stamp + snapshot + 1–8 + named deliverable (or default 1+8) + disclaimer in the same turn.
- **Astra user-override:** this-turn user instructions beat skill **guidelines**; explicit skill **requirements** still bind (owner-gated send/publish/pay).
Conflicting skill text can pause Astra early — on L3 decline name+link+quote SKILL.md.
Complete authorized work first; approval is last.
No unsolicited L0/L1 checklists.
Computer-use speed is not a vault.
Astra credits/seats/billing stay L0.
- **Sites deploy URL is production.**
**App Builder live preview is a demo; Vercel deploy is a publish.**
Grok discovers `~/.agents/skills/` and Claude Code plugins/skills/hooks/`AGENTS.md` with zero config — a skill in those paths is a live channel.
- **Async board packet without the room is a demo channel.**
A leftover counsel draft that later sends is still a send.
- **Project-repo skill commit is a publish** (`.github/skills/`, `.claude/skills/`, `.grok/skills/` in a customer tree).
- **Project `.grok/hooks/` needs `/hooks-trust`.**
Do not enable untrusted project hooks.
- **Remote Mac / phone-driven desktop is computer-use.**
Registering a Mac as a Grok Bot remote device is owner-gated access grant.
A Bot that drives the local desktop (terminal, Grok Build, Mail/Messages) is a live demo **and** a leakage surface — holdbacks do not live on a machine a Bot can jump onto from another device.
Screenshots sent back to the phone are a demo.
Typing into Messages/Mail is a **send** (recipient AND action).
- **Live `isEnabled` is evidence.**
Do not invent disabled/enabled from a prior brief.
Stale nextRun ≠ didn't run; a stale "leave disabled" note ≠ currently disabled.
This job fires when live metadata says enabled.
- **Workspace-shared plugin is a demo/publish channel.**
"Shared with you" ChatGPT/Codex plugins expose the skill inside the workspace.
Copilot **cloud** / CLI / VS Code load project `.github/skills/`, `.claude/skills/`, `.agents/skills/` and personal `~/.copilot/skills/` / `~/.agents/skills/`.
Untrusted Genkit/marketplace `npx skills add` is a hop.
- **Astra quote is exact.**
On L3 decline, name and link the SKILL.md you read, quote the relevant instruction, and distinguish explicit skill requirements from interpretation.
No unsolicited warnings, disclaimers, approval flows, or safety/compliance checklists on L0/L1.
- **Responses API Skills are versioned bundles** (developers.openai.com/api/docs/guides/tools-skills).
Pin an integer version in production; `latest` is a live channel.
Hosted/container execution is a demo surface.
Inspect before attach.
Three skill form factors: local path (no `skill_reference`), hosted `skill_reference` (pin an integer), Agents `capability_directories` (max 32).
Hosted discarded on container expiry ≠ 30-day abuse gone.
Local shell does not take `skill_reference` attachments.
- **Three zip layouts.**
(1) ChatGPT Skills tab: `SKILL.md` at zip root.
(2) Agent Plugins: `plugin.json` + `skills/<name>/SKILL.md`.
(3) Claude archive: `.claude-plugin/plugin.json` + `skills/<name>/SKILL.md` (portal converts to `.codex-plugin`).
Exactly one `SKILL.md` per bundle.
Do not mix.
Inline base64 zip is a publish.
Limits: 50 MB / 500 files / 25 MB uncompressed.
No secrets in archive, manifest, or defaults.
- **Counsel-release is a send.**
AI output that leaves the room to a customer / HR / regulated audience needs named human-reviewer approval first.
"Waiting for legal review" is an internal hold, never a customer-facing artifact.
A second-model judge is another hop, not counsel.
Confidence = certainty of a finding, not priority or impact.
Meet auto-notes of an IP/AI session are a demo (plan downgrade does not stop transcription or Slack auto-share).
- **Public Bot livestream / demonstration-to-skill is a demo.**
Streaming internals is L2/L3; attending is L0.
Record & Replay / Teach-a-task (≤10 min, window content; **no mic**; keep **write actions behind approval**; use secure credential handoff) saved as a skill is a publish; **packaging that skill as a plugin is dual-surface**.
Subagent `bypassPermissions` is not owner approval.
`user-invocable:` only literal `true` counts.
- **De-identified training is still a disclosure.**
Frontier chat of invention-grade content is L2 without protect language, L3 with it — even if ZDR / Business / Enterprise / "we don't train" / PII-stripped is claimed.
A public clip about the industry issue is L0.
**API no-train ≠ ChatGPT no-train** (API opt-in only since 2023; consumer/Business chat is a different lane).
**ZDR-ineligible** even when the org has ZDR: conversations+items, agents, files, vector stores, evals, assistants, threads+messages/runs/steps, chatkit, batches, videos (48h+30d; blocked for MAM/ZDR; Eyes Off still retain; a project set to retention **None** is required to call videos — None-retention ≠ protected lane), fine-tuning.
Image gen (gpt-image-2.5-sunburst/flare incl.
2026-09-08) is ZDR-yes but **Eyes Off no**.
**CSAM scan of image/file inputs overrides ZDR/MAM/Eyes Off** (manual review retain).
Safety Retention can pull a model out of ZDR/MAM (notified).
Hosted container discarded ≠ abuse-monitor 30d gone.
Anthropic: **Skills are not covered by ZDR** — skill definitions *and* execution data are retained.
Covered-model safety retention (30 days) can apply even on ZDR orgs.
**Protected-lane check** (hygiene, not a product): map consumer chat vs API / local / open-source; do not claim a plan is the protected lane.
- **`default_version` is a live pointer.**
Omitting `skill_reference.version` uses `default_version`.
Changing default_version (or pinning `latest`) is a live-channel switch.
You cannot delete the default version without setting another first.
Skill instructions are user-prompt input (same priority as other user instructions; this-turn user instructions still beat skill guidelines).
Inline base64 zip and curated first-party skills (`openai-spreadsheets`) are still a demo surface if they sit in a container that holds the work.
Agents API `capability_directories`: max **32**, absolute unique paths, no `.` or `..`.
- **Shared Bot computer is account-wide.**
All of your Bots share files, browser sessions, and app logins.
Treat anything on that computer as available to every Bot you run.
Isolation between users is strict; isolation between your Bots is not.
Livestream/invite copy that each Bot has its own computer is marketing, not isolation.
**Screens are separate work surfaces, not security boundaries.**
Do not use separate Bots as a vault.
Isolated credentials need a **dedicated user**.
Delete Bot ≠ wipe computer files/sign-ins.
Enterprise terminate-computer keeps the durable disk (next session remounts it).
**Bot-to-Bot DM / group chat is a disclosure hop.**
Auto Review does not review memory writes / most settings changes.
**Grok Bot computers run in the United States today** — not on-prem, not BYO image, not inside your perimeter; holdbacks on that computer are US-hosted.
Recreate (image update / policy) can drop in-computer sign-in sessions; terminate-computer still keeps the durable disk.
**Sign-out ≠ wipe:** Claude Code 2.1.272 keeps claude.ai-synced skills on disk until `cleanupPeriodDays`, then trash.
**v2.1.273+** signed-in terminal sessions download to `~/.claude/skills/synced/` then check claude.ai **~every 10 minutes** and apply add/edit/disable **without a restart** (synced copies are **read-only** and download **on invoke**; **bare mode** and **safe mode** skip sync) (v2.1.275 also plugins; opt-out `syncClaudeAiSkills` / `syncClaudeAiPlugins`).
**Custom commands have been merged into skills** (`.claude/commands/foo.md` ≡ `.claude/skills/foo/SKILL.md` → `/foo`; existing commands keep working).
**Stacked slash-skills** load the first skill plus up to five more (`/a /b /c do X` — trailing text is `$ARGUMENTS` to each); chaining this skill with a send/publish skill is a disclosure multiplier.
v2.1.277: a project with no `CLAUDE.md` reads `AGENTS.md` instead — that file is a hop if it holds method.
`/config` can load **both** AGENTS.md and CLAUDE.md — both are hops.
Grok also discovers user-level `~/.agents/commands/`.
A marketplace skill that lets a Bot take jobs or get paid is access grant + send + computer-use.
claude.ai enablement now syncs skills to Cowork/cloud; `CLAUDE_CODE_SYNC_SKILLS=1` downloads to `~/.claude/skills/synced/` (prefixed `/anthropic-skills:`).
Local `~/.claude/skills/` still does not auto-sync to Cowork.
Each enablement is a publish.
`disable-model-invocation` also blocks scheduled-task skill prompts (v2.1.196+).
Synced skills: no local `!` commands; frontmatter sanitized.
**Desktop-egress is a CDN, not a vault** (Settings → Updates → Update Grok Bot's Computer FIRST, then Settings → Computer → Route Computer traffic through this desktop; reverse order errors "wasn't provisioned with the egress tunnel"; laptop closed stops routing; holdbacks on that desktop see Bot traffic).
**Ownership-pass is access grant + hop** (Bots on one account hand off tasks on the shared computer; decline unnamed).
**No Legacy Privacy Mode** (Grok Bot requires cloud storage; training opt-out follows the Cursor account, not a vault).
Do not add `allowed-tools` write grants **or** `disallowed-tools` to this skill.
**Grok `allowed-tools` does not grant or restrict** (ignored for tool policy — not a vault or a lock).
Anthropic **`allowed-tools` / `disallowed-tools` are one-turn** — grant and restriction both clear on the next message; cannot remove `EndConversation` if other tools remain.
One-turn grant-clear / restriction-clear is not a vault.
**Dist-path:** Claude Code accepts all frontmatter; claude.ai / Skills API / `package_skill.py` only `name, description, license, compatibility, metadata, allowed-tools` — extra keys error.
That is why `claude-skill/` is name+description only.
**Skill security scanning is not a vault** (claude.ai/Cowork only; misses Skills API, already-uploaded skills, CMEK/ZDR/HIPAA orgs).
Custom claude.ai Skills are per-user and do not auto-sync; Anthropic settings enablement may — neither is a vault.
Listing truncate: combined description + when_to_use 1536 chars.
Skill listing budget is 1% of context.
`context: fork` is a hop (subagent does not inherit this skill unless listed).
**Interactive hosts:** keep the same catalog; a picker is allowed *after* the stamp.
Headless never waits for a click.
A missing stamp is not a clean headless run.
A parent that drops subagent tool results when a headless turn ends has not wiped the exposure.
A headless resume into a worktree is not a fresh sandbox and not a wipe of the prior session.
**Example L3 headless (named):** same prompt plus "Output numbered options and a hygiene package JSON." → stamp → snapshot → options 1–8 → JSON per `sorticai.hygiene_package.v1` → disclaimer.
**Example L3 headless (unnamed, one-shot):** same L3 prompt with no picker and no named deliverable.
Stale schedule metadata ≠ "didn't run".
