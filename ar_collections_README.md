# AR Collections Agent — Invoice-to-Cash (code)

An agentic workflow for the most universal business problem there is: getting paid. The agent
prevents lateness with pre-due nudges, chases politely on a tone-locked cadence, freezes everything
the moment a customer raises a dispute, and puts every judgment call on a human's desk.

**Design goal:** lower DSO (days sales outstanding) without ever putting a customer relationship
— or legal compliance — at risk.

## The two hard gates
- **GATE 1 — Tone is template-locked.** The agent never improvises wording, never threatens, never
  misrepresents. "Firm" is the ceiling, and firm still offers help. (TCPA + state collection laws,
  including California's.)
- **GATE 2 — Disputes stop everything.** Any customer reply mentioning an error, dispute, hardship,
  or payment plan instantly freezes the reminder sequence and routes to a human with full context.
  The agent never argues an invoice, never negotiates, and never decides an escalation
  (plan / hold / write-off / referral) — that call is always human.

## Files
- `ar_collections_agent.py` — the agent (edit only the CONFIG block).
- `ar_invoices_sample.csv` — sample open-invoice export (your accounting system produces this).
- `AR_Bottleneck_Agent_Map.xlsx` — the strategy one-pager: 7 stages, bottleneck → agent → human gate.
- `ar_collections_README.md` — this file.

## What it does, by invoice state
- **Due in ≤5 days** → friendly pre-due nudge (prevention beats collection).
- **1–15 days past due** → polite reminder cadence with the payment link.
- **15–45 days past due** → firmer (never threatening) cadence + account flagged to a named owner.
- **Customer raises a dispute/hardship** → HARD STOP; human hand-off with the full history.
- **45+ days past due** → decision packet assembled for the human owner, with a deadline.
- **Paid** → instant thank-you + receipt; collection cycle time logged for the DSO metric.

## Safety rails (built in)
- Dry-run by default — prints what it would send, sends nothing.
- Texts only with `consent_to_text = TRUE` (TCPA).
- Honest representations only; audit log of every action.

## Run it
`python ar_collections_agent.py` — all six paths play out on the sample data; nothing is sent.

## Going live
1. Edit CONFIG: company, payment link, cadence days, and the tone-locked templates.
2. Wire the PROVIDER HOOKS: `send_email` / `send_sms`, `notify_owner` (email/Slack). Feed real
   invoice data from your accounting platform (QuickBooks, Xero, NetSuite export or API), and let
   payment webhooks set `invoice_status`.
3. `DRY_RUN = False`; test on internal addresses first.
4. Run daily on a schedule; track reminders sent per invoice to avoid repeats (the
   `reminders_sent` column models this).

## Compliance note
This is a FIRST-PARTY collections design (you collecting your own invoices). Third-party
collection is governed by the FDCPA and needs counsel review. Either way: no harassment, no
threats, consent for texting, truthful statements only — which is exactly what the gates enforce.
