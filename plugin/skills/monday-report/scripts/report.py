"""Counts the week from the exported lists and fills the Word template. Fixed rules, no AI."""
import argparse, csv, re, sys, zipfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

TEMPLATE, AHEAD = Path(__file__).parent.parent / "assets" / "report-template.docx", 14


def money(x): return f"${x:,.2f}"
def day(d): return f"{d:%a, %b} {d.day}"
def rows(path):
    if not path.exists(): sys.exit(f"{path.name} is missing in {path.parent}")
    with open(path, newline="", encoding="utf-8-sig") as f: return list(csv.DictReader(f))


def when(text, r, name):
    """2026-11-20 or 11/20/2026. Anything else stops with the number and the text, so the list can be corrected."""
    text = (text or "").strip()
    try:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
        return date(int(m[3]), int(m[1]), int(m[2])) if m else date.fromisoformat(text)
    except ValueError: sys.exit(f"{name}: the date \"{text}\" cannot be read. Please write it like 2026-11-20 or 11/20/2026.")


def split(text, amount, name):
    """"2026-12-15,2027-01-15" is two equal parts. "2026-12-15:800,2027-01-15:525" gives the amounts."""
    parts = [x.strip().split(":") for x in text.split(",") if x.strip()]; days = [when(x[0], None, name) for x in parts]
    if all(len(x) == 1 for x in parts): each = (amount / len(parts)).quantize(Decimal("0.01")); sums = [each] * (len(parts) - 1) + [amount - each * (len(parts) - 1)]
    else: sums = [Decimal(x[1]) if len(x) == 2 else Decimal(0) for x in parts]
    if sum(sums) != amount: sys.exit(f"The parts of the plan for {name} add up to {money(sum(sums))}, the invoice is {money(amount)}.")
    return list(zip(days, sums))


def count(folder, today, disputed, plans={}):
    """The week is Monday to Sunday before today. A booking counts in the week it was made, only if it is confirmed."""
    warn, seen = [], {}
    for r in rows(folder / "bookings.csv"):
        if r["booking"] in seen:
            if seen[r["booking"]] != r: sys.exit(f"{r['booking']} is in the list twice with different data. Please correct the list first.")
            warn.append(f"{r['booking']} is in the booking list twice, counted once"); continue
        seen[r["booking"]] = r
    B = [{**r, "made": when(r["booked_on"], r, r["booking"]), "event": when(r["event_date"], r, r["booking"]), "total": Decimal(r["total"]), "open": Decimal(r["total"]) - Decimal(r["paid"] or 0)} for r in seen.values()]
    end = today - timedelta(days=today.weekday() + 1); start = end - timedelta(days=6)
    made = lambda a, b, status: [r for r in B if r["status"] == status and a <= r["made"] <= b]
    new, before = made(start, end, "confirmed"), made(start - timedelta(days=7), start - timedelta(days=1), "confirmed")
    coming = sorted((r for r in B if r["status"] == "confirmed" and r["open"] > 0 and today <= r["event"] <= today + timedelta(days=AHEAD)), key=lambda r: r["event"])
    more = {}
    for p in rows(folder / "payments-not-entered.csv"): more[p["invoice"]] = more.get(p["invoice"], 0) + Decimal(p["amount"])
    bills = {}
    for r in rows(folder / "invoices.csv"):
        if r["invoice"] in bills:
            if bills[r["invoice"]] != r: sys.exit(f"{r['invoice']} is in the invoice list twice with different data. Please correct the list first.")
            warn.append(f"{r['invoice']} is in the invoice list twice, counted once"); continue
        bills[r["invoice"]] = r
    late = [(r["invoice"], Decimal(r["amount"]) - Decimal(r["paid"] or 0) - more.get(r["invoice"], 0)) for r in bills.values() if when(r["due_on"], r, r["invoice"]) < today]
    late, later = {k: v for k, v in late if v > 0}, []
    for nr, text in plans.items():  # with a payment plan only the parts that are past due count as late
        if nr not in bills: sys.exit(f"No such invoice: {nr}")
        if nr not in late: continue  # paid, or not due yet: the plan changes nothing
        amount = Decimal(bills[nr]["amount"]); parts = split(text, amount, nr); paid = amount - late[nr]
        now = max(Decimal(0), sum((s for d, s in parts if d < today), Decimal(0)) - paid); rest = late.pop(nr) - now
        if now: late[nr] = now
        if rest: later.append((nr, rest, min(d for d, s in parts if d >= today)))
    wrong = [d for d in disputed if d not in late and d not in plans]
    if wrong: sys.exit(f"Not a late invoice: {', '.join(wrong)}")
    total = lambda xs: sum((r["total"] for r in xs), Decimal(0))
    diff = total(new) - total(before)
    change = f"{'up' if diff > 0 else 'down'} {money(abs(diff))}" + (f" ({abs(diff) / total(before):.0%})" if total(before) else "") if diff else "no change"
    return {"week": f"{start:%B} {start.day} to {end:%B} {end.day}, {end.year}", "new_count": str(len(new)), "new_total": money(total(new)), "before_count": str(len(before)), "before_total": money(total(before)), "change": change,
        "quotes": str(len(made(start, end, "quote"))), "cancelled": str(len(made(start, end, "cancelled"))), "late_total": money(sum((v for k, v in late.items() if k not in disputed), Decimal(0))), "late_count": str(len([k for k in late if k not in disputed])),
        "later": "; ".join(f"{money(v)} ({nr}, next part {day(d)})" for nr, v, d in later) or "none",
        "disputed": f"{money(sum((late.get(d, Decimal(0)) for d in disputed), Decimal(0)))} ({', '.join(disputed)})" if disputed else "none",
        "events": [{"date": day(r["event"]), "customer": r["customer"], "tent": r["tent"], "open": money(r["open"])} for r in coming], "events_open": money(sum((r["open"] for r in coming), Decimal(0)))}, warn


def fill(xml, d, attention):
    """{{name}} in the template is replaced. The table row with {{customer}} and the paragraph with {{attention}} are repeated."""
    put = lambda part, v: re.sub(r"\{\{(\w+)\}\}", lambda m: escape(v[m[1]]) if m[1] in v else m[0], part)
    def repeat(xml, tag, name, items):
        m = next((m for m in re.finditer(rf"<w:{tag}[ >].*?</w:{tag}>", xml, re.S) if "{{" + name + "}}" in m[0]), None)
        if not m: sys.exit(f"The template has no {{{{{name}}}}}. Type it again in one go, Word sometimes splits it.")
        return xml[: m.start()] + "".join(put(m[0], i) for i in items) + xml[m.end():]
    xml = repeat(xml, "tr", "customer", d["events"] or [{"date": "none", "customer": "", "tent": "", "open": ""}])
    xml = put(repeat(xml, "p", "attention", [{"attention": a} for a in attention]), {k: v for k, v in d.items() if isinstance(v, str)})
    if left := re.findall(r"\{\{\w+\}\}", xml): sys.exit(f"The template asks for something the report does not know: {', '.join(left)}")
    return xml


def main():
    a = argparse.ArgumentParser(); a.add_argument("do", choices=["count", "write"]); a.add_argument("folder", type=Path); a.add_argument("today", type=date.fromisoformat)
    a.add_argument("--disputed", default=""); a.add_argument("--plan", action="append", default=[], help='"I-123=2026-12-15,2027-01-15"'); a.add_argument("--attention", type=Path); a.add_argument("--out", type=Path); a.add_argument("--template", type=Path, default=TEMPLATE); o = a.parse_args()
    d, warn = count(o.folder, o.today, [x.strip() for x in o.disputed.split(",") if x.strip()], dict(x.split("=", 1) for x in o.plan))
    for k, v in d.items(): print(f"{k}: {v}" if isinstance(v, str) else f"{k}: " + "; ".join(" | ".join(e.values()) for e in v))
    if o.disputed: print("NOTE: the disputed amount is NOT part of late_total and late_count. Say it separately, never as 'including'.")
    if d["later"] != "none": print("NOTE: the amount under 'later' is NOT late. It is due later by agreement and not part of late_total.")
    for w in warn: print(f"WARNING: {w}")
    if o.do == "count": return
    lines = [x.strip().lstrip("-* ") for x in o.attention.read_text(encoding="utf-8").splitlines() if x.strip()] if o.attention else []
    out = o.out or o.folder / "Monday-report.docx"
    with zipfile.ZipFile(o.template) as src:
        parts = {i.filename: src.read(i) for i in src.infolist()}
    parts["word/document.xml"] = fill(parts["word/document.xml"].decode(), d, lines or ["Nothing special."]).encode()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, b in parts.items(): z.writestr(n, b)
    print(f"Written: {out}")


if __name__ == "__main__": main()
