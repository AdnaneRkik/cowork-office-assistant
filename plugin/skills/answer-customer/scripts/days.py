"""Prints the weekday of a date and how many days it is from today. Fixed rules, no AI.
python3 days.py 2026-12-21 2027-09-11 2027-01-16        (today first, then one or more dates)"""
import sys
from datetime import date

try: today, *dates = [date.fromisoformat(x) for x in sys.argv[1:]]
except ValueError as e: sys.exit(f"Write each date like 2027-09-11, today first. {e}")
if not dates: sys.exit("Give today and at least one more date.")
for d in dates:
    n = (d - today).days
    print(f"{d:%A, %B} {d.day}, {d.year}: " + ("today" if n == 0 else f"{n} days from today" if n > 0 else f"{-n} days ago"))
