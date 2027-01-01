"""Makes public/runs.json, the pictures of the report, the plugin file and the results in the README from the stored runs. Asks no AI."""
import json, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).parent.parent; sys.path.insert(0, str(ROOT / "eval")); import run
from expected import WEEKS
ARMS, TASKS = run.ARMS, run.TASKS; load = lambda p: json.loads(p.read_text(encoding="utf-8")); D = {(w, a, t): load(ROOT / f"eval/runs/{w}-{a}-{t}.json") for w in WEEKS for a in ARMS for t in TASKS}
score = {a: {w: [sum(ok for t in TASKS for _, ok, _ in run.grade(w, t, D[w, a, t])), sum(len(run.grade(w, t, D[w, a, t])) for t in TASKS)] for w in WEEKS} | {"minutes": int(sum(D[w, a, t]["seconds"] for w in WEEKS for t in TASKS) / 60 + .5)} for a in ARMS}
inbox = {f.name: f.read_text(encoding="utf-8") for f in sorted((ROOT / "office/december/Inbox").glob("*.txt"))}
body = lambda t: re.sub(r"\s*\u2014\s*", " - ", re.sub(r"^(?:(?:From|To|Subject|Date):[^\n]*\n)+\s*", "", t.strip()))  # the stored runs keep the original text
replies = [{"file": f, "mail": t, **{a: body(D["december", a, "replies"]["files"].get(f"Replies/{f}", "(no reply)")) for a in ARMS}} for f, t in inbox.items()]
def late(p):  # the total for late money a report gives
    t = "\n".join(v for k, v in load(p)["files"].items() if k.endswith(".docx")); m = re.search(r"total[^$\n]{0,60}(?:late|past due|unpaid)[^$]{0,120}(\$[\d,.]+\d)|(\$[\d,.]+\d) is past due on", t, re.I); return (m[1] or m[2]).removesuffix(".00") if m else None
again = {a: [[late(p), load(p)["seconds"]] for d in ("runs", "repeat/2", "repeat/3", "repeat/4") if (p := ROOT / f"eval/{d}/december-{a}-report.json")] for a in ("handbook", "plugin")}
reports = {a: next(v for k, v in D["december", a, "report"]["files"].items() if k.endswith(".docx")) for a in ARMS}
drafts = [v for _, v in sorted(D["december", "plugin", "chase"]["files"].items())]
P = ROOT / "public"; P.mkdir(exist_ok=True)
(P / "runs.json").write_text(json.dumps({"score": score, "replies": replies, "again": again, "drafts": drafts, "invoices": (ROOT / "office/december/invoices.csv").read_text(), "notes": (ROOT / "office/december/team-notes.txt").read_text()}, ensure_ascii=False), encoding="utf-8")
def pack(out, src):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store": z.write(f, f.relative_to(src))
pack(P / "quarrywick-office.plugin", ROOT / "plugin"); pack(P / "sample-office.zip", ROOT / "office/december")
if "--pictures" in sys.argv:  # needs LibreOffice and pdftoppm
    with tempfile.TemporaryDirectory() as t:
        for a in ("plain", "plugin"):
            shutil.copy(ROOT / f"eval/runs/december-{a}-report.docx", f"{t}/{a}.docx"); subprocess.run(["soffice", "--headless", "--convert-to", "pdf", f"{a}.docx"], cwd=t, capture_output=True); subprocess.run(["pdftoppm", "-r", "110", "-png", "-f", "1", "-l", "1", "-singlefile", f"{a}.pdf", a], cwd=t); shutil.copy(f"{t}/{a}.png", P / f"report-{a}.png")
N = {"plain": "Claude alone, only the files", "handbook": "Claude with the rules as a handbook in the folder", "plugin": "Claude with this plugin"}
rows = "".join(f"| {N[a]} | {score[a]['december'][0]} of {score[a]['december'][1]} | {score[a]['january'][0]} of {score[a]['january'][1]} | {score[a]['minutes']} min |\n" for a in ARMS)
tell = lambda a: ", ".join(f"{s} s" for _, s in again[a]) + ", late money " + " / ".join(sorted({str(t) for t, _ in again[a]}))
text = f"<!-- results -->\n| | December week | January week | Time for all six jobs |\n|---|---|---|---|\n{rows}\nThe December report, asked four times. With the handbook: {tell('handbook')}. With the plugin: {tell('plugin')}.\n<!-- end -->"
(ROOT / "README.md").write_text(re.sub(r"<!-- results -->.*<!-- end -->", lambda m: text, (ROOT / "README.md").read_text(encoding="utf-8"), flags=re.S), encoding="utf-8"); print(text)
