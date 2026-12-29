"""Decides who gets which reminder and fills the texts. Fixed rules, no AI. Writes drafts, sends nothing."""
import argparse, csv, re, sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

GRACE, FIRST, SECOND, SMALL, TIME = 7, 21, 45, Decimal(25), 7  # days late, days late, days late, dollars, days to pay
TEXTS = Path(__file__).parent.parent / "assets"


def money(x): return f"${x:,.2f}"
def day(d): return f"{d:%A, %B} {d.day}"
def rows(path):
    if not path.exists(): sys.exit(f"{path.name} is missing in {path.parent}")
    with open(path, newline="", encoding="utf-8-sig") as f: return list(csv.DictReader(f))


def late(folder, today):
    """Every invoice that is past due and not fully paid, after the payments that are not entered yet."""
    more = {}
    for p in rows(folder / "payments-not-entered.csv"): more[p["invoice"]] = more.get(p["invoice"], 0) + Decimal(p["amount"])
    out, paid = [], []
    for r in rows(folder / "invoices.csv"):
        due, left = date.fromisoformat(r["due_on"]), Decimal(r["amount"]) - Decimal(r["paid"] or 0) - more.get(r["invoice"], 0)
        x = {**r, "due": due, "left": left, "days": (today - due).days}
        if x["days"] > 0: (out if left > 0 else paid).append(x)
    return out, [x for x in paid if x["invoice"] in more]


def plan(open_, hold):
    """One decision per customer. The oldest invoice sets the tone, invoices on hold are left out."""
    by, none = {}, []
    for x in open_:
        if x["invoice"] in hold: none.append((x["customer"], x["invoice"], x["left"], f"on hold: {hold[x['invoice']]}"))
        else: by.setdefault(x["email"].lower(), []).append(x)
    mails, call = [], []
    for xs in by.values():
        xs.sort(key=lambda x: x["due"])
        total, days, who, nr = sum(x["left"] for x in xs), xs[0]["days"], xs[0]["customer"], ", ".join(x["invoice"] for x in xs)
        if total < SMALL: none.append((who, nr, total, f"less than ${SMALL}, not worth an email"))
        elif days > SECOND: call.append((who, nr, total, f"{days} days late, the owner calls"))
        elif days <= GRACE: none.append((who, nr, total, f"only {days} days late, we wait until day {GRACE + 1}"))
        else: mails.append(("first" if days <= FIRST else "second", xs, total))
    return mails, call, none


def text(kind, xs, total, today):
    nr = [x["invoice"] for x in xs]
    several = len(xs) > 1
    lines = "\n".join(f"Invoice {x['invoice']}, due {day(x['due'])}: {money(x['left'])}{' (rest)' if x['left'] != Decimal(x['amount']) else ''}" for x in xs)
    name = xs[0]["contact"]
    return (TEXTS / f"{kind}.txt").read_text(encoding="utf-8").format(
        email=xs[0]["email"], name=name, numbers=" and ".join(nr), total=money(total), lines=lines, deadline=day(today + timedelta(days=TIME)),
        invoices=("invoices " if several else "invoice ") + " and ".join(nr))


def main():
    a = argparse.ArgumentParser(); a.add_argument("do", choices=["list", "write"]); a.add_argument("folder", type=Path); a.add_argument("today", type=date.fromisoformat)
    a.add_argument("--hold", action="append", default=[], help='"I-123=reason"'); a.add_argument("--out", type=Path); o = a.parse_args()
    open_, paid = late(o.folder, o.today)
    if o.do == "list":
        for x in open_: print(f"{x['invoice']} | {x['customer']} | {money(x['left'])} open | {x['days']} days late | note: {x['note'] or 'none'}")
        for x in paid: print(f"{x['invoice']} | {x['customer']} | paid, not entered in the invoice list yet")
        return
    hold = dict(h.split("=", 1) if "=" in h else (h, "no reason given") for h in o.hold)
    wrong = [h for h in hold if h not in {x["invoice"] for x in open_}]
    if wrong: sys.exit(f"Not in the list of late invoices: {', '.join(wrong)}. Nothing was written.")
    mails, call, none = plan(open_, hold); out = o.out or o.folder / "Drafts"; out.mkdir(parents=True, exist_ok=True)
    for kind, xs, total in mails:
        name = re.sub(r"[^A-Za-z0-9]+", "-", xs[0]["customer"]).strip("-") + ".txt"; (out / name).write_text(text(kind, xs, total, o.today), encoding="utf-8")
        print(f"DRAFT {name}: {xs[0]['customer']}, {', '.join(x['invoice'] for x in xs)}, {money(total)}, {"friendly" if kind == "first" else "firm"} reminder")
    for w, nr, t, why in call: print(f"OWNER CALLS {w}, {nr}, {money(t)}: {why}")
    for w, nr, t, why in none: print(f"NO EMAIL {w}, {nr}, {money(t)}: {why}")
    for x in paid: print(f"NO EMAIL {x['customer']}, {x['invoice']}: paid, please enter it in the invoice list")
    print("Drafts only. Nothing was sent.")


if __name__ == "__main__": main()
