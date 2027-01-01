import csv, io, re, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
ROOT = Path(__file__).parent.parent; CHASE, REPORT = ROOT / "plugin/skills/chase-invoices/scripts/chase.py", ROOT / "plugin/skills/monday-report/scripts/report.py"
def go(*a): return subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True)
def folder(t, bookings=(), invoices=(), payments=()):
    for name, head, rows in (("bookings", "booking,booked_on,event_date,customer,tent,status,total,paid", bookings), ("invoices", "invoice,customer,contact,email,sent_on,due_on,amount,paid,note", invoices), ("payments-not-entered", "date,invoice,amount", payments)): (Path(t) / f"{name}.csv").write_text("\n".join([head, *rows]) + "\n", encoding="utf-8")
    return t
inv = lambda nr, due, amount, paid=0, who="a": f"{nr},Firm {who},Ann,{who}@x.example.com,2026-10-01,{due},{amount},{paid},"

class Chase(unittest.TestCase):
    def test_limits_of_each_step(self):
        for due, want in (("2026-12-21", ""), ("2026-12-14", "only 7 days"), ("2026-12-13", "friendly"), ("2026-11-30", "friendly"), ("2026-11-29", "firm"), ("2026-11-06", "firm"), ("2026-11-05", "OWNER CALLS")):
            with tempfile.TemporaryDirectory() as t: r = go(CHASE, "write", folder(t, invoices=[inv("I-1", due, 100)]), "2026-12-21"); self.assertIn(want, r.stdout, due); self.assertEqual(r.returncode, 0); self.assertEqual("I-1" in r.stdout, bool(want))
    def test_one_email_per_customer_with_the_rest(self):
        with tempfile.TemporaryDirectory() as t:
            r = go(CHASE, "write", folder(t, invoices=[inv("I-1", "2026-11-20", "100.10", 50), inv("I-2", "2026-12-10", "0.20"), inv("I-3", "2026-12-10", "30", who="b")], payments=["2026-12-20,I-3,30"]), "2026-12-21"); files = list((Path(t) / "Drafts").iterdir())
            self.assertEqual(len(files), 1); m = files[0].read_text(); self.assertIn("$50.30", m); self.assertIn("(rest)", m); self.assertIn("Monday, December 28", m); self.assertNotRegex(m, r"[{}]"); self.assertIn("Firm b, I-3: paid", r.stdout)
    def test_hold_and_typing_mistake(self):
        with tempfile.TemporaryDirectory() as t:
            folder(t, invoices=[inv("I-1", "2026-12-01", 100)]); self.assertIn("on hold: broken", go(CHASE, "write", t, "2026-12-21", "--hold", "I-1=broken").stdout); r = go(CHASE, "write", t, "2026-12-21", "--hold", "I-9=x"); self.assertNotEqual(r.returncode, 0); self.assertIn("I-9", r.stderr)

class Days(unittest.TestCase):
    def test_weekday_and_distance(self):
        r = go(ROOT / "plugin/skills/answer-customer/scripts/days.py", "2026-12-21", "2027-09-11", "2026-12-21").stdout; self.assertIn("Saturday, September 11, 2027: 264 days from today", r); self.assertIn("Monday, December 21, 2026: today", r)
    def test_the_check_finds_a_wrong_weekday(self):
        sys.path.insert(0, str(ROOT / "eval")); from run import wrong_days
        self.assertEqual(wrong_days("Your tent is booked for Saturday, September 11.", "2026-12-21"), []); self.assertEqual(wrong_days("See you on Friday, September 11.", "2026-12-21"), ["Friday, September 11 is a Saturday"])

class Double(unittest.TestCase):
    def test_an_invoice_that_is_there_twice_counts_once(self):
        with tempfile.TemporaryDirectory() as t:
            folder(t, invoices=[inv("I-1", "2026-12-01", 100)] * 2)
            for s, do in ((REPORT, "count"), (CHASE, "list")): r = go(s, do, t, "2026-12-21").stdout; self.assertIn("twice, counted once", r); self.assertNotIn("$200.00", r)
            folder(t, invoices=[inv("I-1", "2026-12-01", 100), inv("I-1", "2026-12-01", 90)]); self.assertNotEqual(go(CHASE, "list", t, "2026-12-21").returncode, 0)

class Old(unittest.TestCase):
    @unittest.skipIf(sys.version_info < (3, 12), "older Python refuses such a file by itself")
    def test_no_quotes_that_only_new_python_accepts(self):  # Cowork may run an older Python than your computer
        import tokenize
        for f in (ROOT / "plugin").rglob("*.py"):
            open_ = []
            for k in tokenize.generate_tokens(io.StringIO(f.read_text(encoding="utf-8")).readline):
                name = tokenize.tok_name[k.type]
                if name in ("STRING", "FSTRING_START"): self.assertNotIn(k.string.lstrip("rbfRBF")[0], open_, f"{f.name} line {k.start[0]}")
                if name == "FSTRING_START": open_.append(k.string.lstrip("rbfRBF"))
                if name == "FSTRING_END": open_.pop()

class Report(unittest.TestCase):
    def test_both_weeks_against_a_second_way_of_counting(self):
        for week, today, start, end, disputed in (("december", "2026-12-21", "2026-12-14", "2026-12-20", "I-491"), ("january", "2027-01-11", "2027-01-04", "2027-01-10", "I-522")):
            f = ROOT / "office" / week; r = go(REPORT, "count", f, today, "--disputed", disputed).stdout; rows = {tuple(x.values()) for x in csv.DictReader(io.StringIO((f / "bookings.csv").read_text()))}
            total = sum(float(x[6]) for x in rows if x[5] == "confirmed" and start <= x[1] <= end); self.assertIn(f"new_total: ${total:,.2f}", r)
            paid = {}; [paid.__setitem__(p["invoice"], float(p["amount"])) for p in csv.DictReader(io.StringIO((f / "payments-not-entered.csv").read_text()))]
            late = sum(float(i["amount"]) - float(i["paid"]) - paid.get(i["invoice"], 0) for i in csv.DictReader(io.StringIO((f / "invoices.csv").read_text())) if i["due_on"] < today and i["invoice"] != disputed); self.assertIn(f"late_total: ${late:,.2f}", r)
    def test_payment_plan_counts_only_what_is_past_due(self):
        f = ROOT / "office/december"; r = go(REPORT, "count", f, "2026-12-21", "--disputed", "I-491", "--plan", "I-499=2026-12-15,2027-01-15").stdout
        self.assertIn("late_total: $9,388.50", r); self.assertIn("later: $662.50 (I-499, next part Fri, Jan 15)", r)
        with tempfile.TemporaryDirectory() as t:  # nothing paid yet: the first part is late, the second is not
            folder(t, invoices=[inv("I-1", "2026-11-01", "100.01")]); r = go(REPORT, "count", t, "2026-12-21", "--plan", "I-1=2026-12-15,2027-01-15").stdout; self.assertIn("late_total: $50.00", r); self.assertIn("later: $50.01", r)
            self.assertIn("late_total: $80.00", go(REPORT, "count", t, "2026-12-21", "--plan", "I-1=2026-12-15:80,2027-01-15:20.01").stdout); self.assertNotEqual(go(REPORT, "count", t, "2026-12-21", "--plan", "I-1=2026-12-15:80,2027-01-15:80").returncode, 0)
    def test_a_plan_on_an_invoice_that_is_not_late_changes_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            folder(t, invoices=[inv("I-1", "2027-01-31", 100), inv("I-2", "2026-11-01", 40)]); r = go(REPORT, "count", t, "2026-12-21", "--plan", "I-1=2027-02-15,2027-03-15"); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("late_total: $40.00", r.stdout)
            r = go(REPORT, "count", t, "2026-12-21", "--plan", "I-9=2027-02-15,2027-03-15"); self.assertNotEqual(r.returncode, 0); self.assertIn("No such invoice: I-9", r.stderr)
    def test_dates_the_american_way_and_dates_nobody_can_read(self):
        with tempfile.TemporaryDirectory() as t:
            folder(t, invoices=[inv("I-1", "11/20/2026", 100)]); self.assertIn("late_total: $100.00", go(REPORT, "count", t, "2026-12-21").stdout); self.assertIn("31 days late", go(CHASE, "list", t, "2026-12-21").stdout)
            folder(t, invoices=[inv("I-1", "20 Nov", 100)])
            for s, do in ((REPORT, "count"), (CHASE, "list")): r = go(s, do, t, "2026-12-21"); self.assertIn('I-1: the date "20 Nov" cannot be read', r.stderr); self.assertNotIn("Traceback", r.stderr)
    def test_last_day_of_the_window_counts(self):
        row = lambda n, d: f"Q{n},2026-11-01,{d},C{n},t,confirmed,100,30"
        with tempfile.TemporaryDirectory() as t: r = go(REPORT, "count", folder(t, bookings=[row(1, "2027-01-04"), row(2, "2027-01-05"), row(3, "2026-12-21"), row(4, "2026-12-20")]), "2026-12-21").stdout; self.assertIn("events_open: $140.00", r)
    def test_same_number_twice_with_other_data_stops(self):
        with tempfile.TemporaryDirectory() as t: r = go(REPORT, "count", folder(t, bookings=["Q1,2026-12-15,2027-05-01,A,t,confirmed,100,0", "Q1,2026-12-15,2027-05-01,A,t,confirmed,200,0"]), "2026-12-21"); self.assertNotEqual(r.returncode, 0); self.assertIn("twice", r.stderr)
    def test_word_file(self):
        with tempfile.TemporaryDirectory() as t:
            folder(t, bookings=["Q1,2026-12-15,2026-12-30,Ann & <Bo>,t,confirmed,100,0"]); (Path(t) / "a.txt").write_text("- First & second\n\nThird\n"); r = go(REPORT, "write", t, "2026-12-21", "--attention", Path(t) / "a.txt"); self.assertEqual(r.returncode, 0, r.stderr)
            x = zipfile.ZipFile(Path(t) / "Monday-report.docx").read("word/document.xml").decode(); self.assertIn("Ann &amp; &lt;Bo&gt;", x); self.assertIn("First &amp; second", x); self.assertNotIn("{{", x); __import__("xml.dom.minidom").dom.minidom.parseString(x)
    def test_empty_week(self):
        with tempfile.TemporaryDirectory() as t: r = go(REPORT, "write", folder(t), "2026-12-21"); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("no change", r.stdout)

if __name__ == "__main__": unittest.main()
