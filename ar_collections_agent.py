"""
AR Collections Agent  —  Invoice-to-Cash
==========================================
WHAT THIS DOES
  For every open invoice, this agent:
    1. PREVENTS lateness: friendly pre-due nudge before the deadline,
    2. CHASES politely: a staged, tone-locked reminder sequence as an invoice ages,
    3. HARD-STOPS on disputes: any reply mentioning an error, dispute, or hardship freezes
       the sequence instantly and routes to a human with full context, and
    4. PREPS the escalation: at 45+ days it assembles a decision packet (history, contacts,
       amounts) and puts the payment-plan / write-off / referral call on a HUMAN's desk.
  When an invoice is paid, it closes the loop with a thank-you + receipt and logs cycle time.

THE HARD GATES
  GATE 1 — Tone is template-locked. The agent never improvises wording, never threatens,
           never misrepresents. Firm is the ceiling. (TCPA + state collection laws.)
  GATE 2 — Disputes stop everything. The agent never argues an invoice, never negotiates
           a payment plan, never decides an escalation. Humans own all of it.

SAFETY
  - DRY_RUN = True by default: prints what it WOULD send, sends nothing.
  - Texts only with consent_to_text = TRUE.
  - Every action written to an audit log.
"""

import csv, sys
from datetime import datetime, timezone

# =====================================================================
#  CONFIG  —  EDIT THIS SECTION
# =====================================================================
DRY_RUN = True
INVOICES_CSV = "ar_invoices_sample.csv"
AUDIT_LOG    = "ar_collections_audit_log.csv"

COMPANY_NAME = "Acme Services"
FROM_NAME    = "Jordan in Accounts"
PAYMENT_LINK = "https://pay.acme.example/inv"
BILLING_EMAIL= "billing@acme.example"

PRE_DUE_DAYS     = 5          # nudge this many days BEFORE due date
REMINDER_DAYS    = (1, 7, 14) # early-overdue cadence (days past due)
FIRM_DAYS        = (15, 30)   # late-overdue cadence
ESCALATE_DAY     = 45         # decision packet to a human

DISPUTE_KEYWORDS = ("dispute", "error", "incorrect", "wrong", "overcharg", "quoted",
                    "hardship", "can't pay", "cannot pay", "payment plan", "extension")

# ---- Tone-locked templates. Edit wording here and ONLY here. ----
T_PRE_DUE  = ("Hi {first}, a friendly heads-up that invoice {inv} (${amount:,.0f}) is due in {days} days. "
              "You can pay anytime here: {link}/{inv}. Thanks so much! — {from_name}, {company}")
T_POLITE   = ("Hi {first}, just a gentle reminder that invoice {inv} (${amount:,.0f}) is now {dpd} day(s) past due. "
              "Here's the payment link for convenience: {link}/{inv}. If it's already on the way, please ignore this. "
              "Any questions, just reply! — {from_name}")
T_FIRM     = ("Hi {first}, invoice {inv} (${amount:,.0f}) is now {dpd} days past due. We'd appreciate payment at your "
              "earliest convenience: {link}/{inv}. If something is preventing payment, reply and we'll connect you "
              "with {owner} directly to sort it out. — {from_name}, {company}")
T_THANKYOU = ("Hi {first}, we've received payment for invoice {inv} — thank you! Your receipt is attached. "
              "We appreciate your business. — {from_name}, {company}")

# =====================================================================
#  PROVIDER HOOKS
# =====================================================================
def send_email(to, subject, body):
    if DRY_RUN: print(f"      [DRY-RUN EMAIL] to {to}  |  {subject}"); return True
    raise NotImplementedError("Add your email provider in send_email().")

def send_sms(to, body):
    if DRY_RUN: print(f"      [DRY-RUN TEXT]  to {to}"); return True
    raise NotImplementedError("Add your SMS provider in send_sms().")

def notify_owner(owner, subject, body):
    if DRY_RUN: print(f"      [DRY-RUN → {owner}]  |  {subject}"); return True
    raise NotImplementedError("Route to the account owner (email/Slack) in notify_owner().")

# =====================================================================
#  ENGINE
# =====================================================================
def is_true(v): return str(v).strip().lower() in ("true","yes","y","1")
def to_int(v):
    try: return int(v or 0)
    except ValueError: return 0

def reach(inv, body, subject):
    send_email(inv["contact_email"], subject, body)
    if inv["contact_phone"] and is_true(inv["consent_to_text"]):
        send_sms(inv["contact_phone"], body)
    elif inv["contact_phone"]:
        print("      (text skipped — no consent)")

def fill(t, inv, **kw):
    return t.format(first=inv["contact_first"], inv=inv["invoice_id"],
                    amount=float(inv["amount_usd"]), link=PAYMENT_LINK,
                    from_name=FROM_NAME, company=COMPANY_NAME,
                    owner=inv["account_owner"], **kw)

def process(inv, audit):
    iid = inv["invoice_id"]; cust = inv["customer_name"]
    dpd = to_int(inv["days_past_due"]); amt = float(inv["amount_usd"])
    owner = inv["account_owner"]; sent = to_int(inv["reminders_sent"])
    print(f"\n• {iid}  {cust}  ${amt:,.0f}  ({dpd:+d} days vs due)")

    # ---- Paid -> thank-you + metrics ----
    if inv["invoice_status"].strip().lower() == "paid":
        print("   PAID ✓ — sending thank-you + receipt, logging cycle time.")
        reach(inv, fill(T_THANKYOU, inv), subject=f"Thank you — invoice {iid} received")
        audit.append([iid, cust, "paid_thankyou", f"cycle {dpd}dpd, {sent} reminders"]); return

    # ---- GATE 2: dispute / hardship -> hard stop, human hand-off ----
    reply = (inv.get("customer_reply") or "").strip().lower()
    if reply and any(k in reply for k in DISPUTE_KEYWORDS):
        print("   DISPUTE/HARDSHIP detected — HARD STOP. Sequence frozen; routing to a human.")
        print("   The agent will not argue the invoice, negotiate, or send further reminders.")
        notify_owner(owner, f"DISPUTE — {iid} {cust} (${amt:,.0f})",
                     f"Customer reply: \"{inv['customer_reply']}\". All automated reminders are paused. "
                     "Please take this conversation personally — resolution, plan, or correction is your call.")
        audit.append([iid, cust, "dispute_frozen", "human hand-off"]); return

    # ---- Escalation: 45+ days -> decision packet for a human ----
    if dpd >= ESCALATE_DAY:
        print(f"   {dpd} days past due — assembling decision packet for {owner}. The agent does not choose.")
        notify_owner(owner, f"DECISION NEEDED — {iid} {cust} ${amt:,.0f}, {dpd} days past due",
                     f"History: {sent} reminders sent, no payment, no dispute raised. "
                     "Options: payment plan / service hold / write-off / collections referral. "
                     "Your call — please decide this week.")
        audit.append([iid, cust, "escalation_packet", f"{dpd}dpd"]); return

    # ---- Firm stage: 15-45 days ----
    if dpd >= FIRM_DAYS[0]:
        print(f"   Late-overdue ({dpd}d) — firm (never threatening) reminder + flagged to {owner}.")
        reach(inv, fill(T_FIRM, inv, dpd=dpd), subject=f"Invoice {iid} — {dpd} days past due")
        notify_owner(owner, f"Aging account — {iid} {cust}", f"${amt:,.0f} now {dpd} days past due. On firm cadence.")
        audit.append([iid, cust, "firm_reminder", f"{dpd}dpd"]); return

    # ---- Polite stage: 1-15 days ----
    if dpd >= 1:
        print(f"   Early-overdue ({dpd}d) — polite reminder on cadence.")
        reach(inv, fill(T_POLITE, inv, dpd=dpd), subject=f"Friendly reminder — invoice {iid}")
        audit.append([iid, cust, "polite_reminder", f"{dpd}dpd"]); return

    # ---- Pre-due prevention ----
    if -dpd <= PRE_DUE_DAYS:
        print(f"   Due in {-dpd} days — pre-due nudge (prevention beats collection).")
        reach(inv, fill(T_PRE_DUE, inv, days=-dpd), subject=f"Heads-up: invoice {iid} due soon")
        audit.append([iid, cust, "pre_due_nudge", f"due in {-dpd}d"]); return

    print("   Not yet in any window — no action.")
    audit.append([iid, cust, "no_action", f"{dpd}dpd"])

def main():
    now = datetime.now(timezone.utc)
    try:
        with open(INVOICES_CSV, newline="", encoding="utf-8") as f:
            invoices = list(csv.DictReader(f))
    except FileNotFoundError:
        sys.exit(f"Missing {INVOICES_CSV}")
    print(f"AR Collections Agent — {'DRY-RUN (nothing sent)' if DRY_RUN else 'LIVE'}")
    audit = []
    for inv in invoices:
        process(inv, audit)
    stamp = now.isoformat(timespec="seconds"); new = True
    try: open(AUDIT_LOG, "x").close()
    except FileExistsError: new = False
    with open(AUDIT_LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new: w.writerow(["run_at_utc","invoice_id","customer","action","detail"])
        for r in audit: w.writerow([stamp]+r)
    print(f"\nDone. Processed {len(audit)} invoice(s). Log: {AUDIT_LOG}")

if __name__ == "__main__":
    main()
