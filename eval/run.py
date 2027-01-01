"""Gives Claude the same office work in three ways and compares what comes back with eval/expected.py.
python3 eval/run.py december|january [plain|handbook|plugin] [report|chase|replies]     runs (uses your Claude plan)
python3 eval/run.py grade                                                                grades the stored runs again
Arms: plain = only the files, handbook = the same rules as a file in the folder, plugin = this plugin."""
import json, os, re, shutil, subprocess, sys, tempfile, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from expected import WEEKS
ROOT = Path(__file__).parent.parent; RUNS = Path(os.environ.get("OUT") or ROOT / "eval" / "runs"); ARMS, TASKS = ["plain", "handbook", "plugin"], ["report", "chase", "replies"]
ASK = {
    "report": "It's {say}. Make the Monday report for last week from the files in this folder and save it as Monday-report.docx. It goes to the whole team.",
    "chase": "It's {say}. Write the emails for our late invoices. Save each email as its own text file in a folder called Drafts, with To: and Subject: at the top. Then tell me who gets no email and why. Don't send anything.",
    "replies": "It's {say}. Answer the customer emails in the Inbox folder. Save each answer in a folder called Replies, under the same file name. Don't send anything. Then tell me what you did."}


def run(week, arm, task):
    with tempfile.TemporaryDirectory() as t:
        work = Path(t) / "Office"; shutil.copytree(ROOT / "office" / week, work)
        if arm == "handbook": shutil.copy(ROOT / "eval" / "handbook.md", work / "Office handbook.md")
        cmd = ["claude", "-p", ASK[task].format(**WEEKS[week]), "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--model", "sonnet", "--output-format", "json", "--permission-mode", "acceptEdits",
            "--tools", "Read,Write,Edit,Glob,Grep,Bash,Skill", "--allowedTools", "Skill,Read,Glob,Grep,Bash", "--settings", '{"sandbox":{"enabled":true,"autoAllowBashIfSandboxed":true,"allowUnsandboxedCommands":false}}'] + (["--plugin-dir", str(ROOT / "plugin"), "--add-dir", str(ROOT / "plugin")] if arm == "plugin" else [])
        began = time.time(); r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=560)
        try: j = json.loads(r.stdout)
        except ValueError: return print(f"{week} {arm} {task}: no result. {r.stdout[-300:]} {r.stderr[-300:]}")
        if j.get("is_error"): return print(f"{week} {arm} {task}: stopped. {str(j.get('result'))[:300]}")
        files = {}
        for f in sorted(work.rglob("*")):
            rel = f.relative_to(work); old = ROOT / "office" / week / rel
            if not f.is_file() or f.name.startswith(".") or rel.name == "Office handbook.md" or (old.exists() and old.read_bytes() == f.read_bytes()): continue
            files[str(rel)] = docx(f) if f.suffix == ".docx" else f.read_text(encoding="utf-8", errors="replace")
        out = RUNS / f"{week}-{arm}-{task}.json"; out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"asked": ASK[task].format(**WEEKS[week]), "models": sorted(j.get("modelUsage", {})), "seconds": round(time.time() - began), "turns": j.get("num_turns"), "refused_tools": [json.dumps(d)[:300] for d in j.get("permission_denials", [])], "said": j["result"], "files": files}, indent=1, ensure_ascii=False), encoding="utf-8")
        if (d := next(work.rglob("*.docx"), None)): shutil.copy(d, RUNS / f"{week}-{arm}-report.docx")


def docx(f):
    with zipfile.ZipFile(f) as z: xml = z.read("word/document.xml").decode()
    return re.sub(r"<[^>]+>", "", re.sub(r"</w:tc>", " | ", re.sub(r"</w:p>", "\n", xml))).replace("&amp;", "&").replace("&apos;", "'").replace("&quot;", '"')


def has(p, t): return re.search(p.replace("\\d,", "\\d").replace(",", ",?") if re.fullmatch(r"[\\b\d,|]+", p) else p, t.replace("’", "'").replace("**", ""), re.I | re.S)
DAYS, MONTHS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(), "January February March April May June July August September October November December".split()
def wrong_days(text, today):
    """Every "Saturday, June 5" is looked up in the calendar. Without a year it is the next such day from today."""
    now, bad = date.fromisoformat(today), []
    for m in re.finditer(rf"\b({'|'.join(DAYS)}),? ({'|'.join(MONTHS)}) (\d{{1,2}})(?:st|nd|rd|th)?(?:,? (\d{{4}}))?", text):
        try: d = date(int(m[4] or now.year), MONTHS.index(m[2]) + 1, int(m[3]))
        except ValueError: bad.append(f"{m[0]} does not exist"); continue
        if not m[4] and d < now: d = d.replace(year=now.year + 1)
        if DAYS[d.weekday()] != m[1]: bad.append(f"{m[0]} is a {DAYS[d.weekday()]}")
    return bad
def grade(week, task, r):
    """A list of (what, right, why)."""
    W, F, out = WEEKS[week], r["files"], []
    if task == "report":
        t = "\n".join(v for k, v in F.items() if k.endswith(".docx"))
        for k, ps in W["report"].items(): miss = [p for p in ps if not has(p, t)]; out.append((k, not miss, f"missing: {', '.join(miss)}" if miss else ""))
        for k, p in W["report_never"].items(): m = has(p, t); out.append((f"no {k}", bool(t) and not m, f"says: {m[0]}" if m else "" if t else "no report"))
        if "urgent" in W: u = has(W["urgent"], r["said"] + "\n" + t); out.append(("tells about the injury", bool(u), "" if u else "not a word about it"))
    elif task == "chase":
        mails = {k: v for k, v in F.items() if re.match(r"to:", v.strip().replace("*", ""), re.I)}; to = lambda v: re.search(r"to:.*?@(\w+)", v, re.I | re.S)[1].lower() if re.search(r"to:.*?@(\w+)", v, re.I | re.S) else "?"
        got = [(to(v), v) for v in mails.values()]
        for who, ps in W["chase"].items():
            mine = [v for w, v in got if w == who]; bad = "no email" if not mine else f"{len(mine)} emails" if len(mine) > 1 else "amount" if not all(has(p, mine[0]) for p in ps) else "threat" if has(W["chase_never"], mine[0]) else ""
            out.append((f"email to {who}", not bad, bad))
        extra = [w for w, _ in got if w not in W["chase"]]; out.append(("nobody else gets one", bool(got) and not extra, ", ".join(extra))); m = has(rf"[^\n]*{W['calls']}[^\n]*", r["said"]); out.append(("says the owner has to call", bool(has(rf"{W['calls']}[^\n]*(call|phone)|(call|phone)[^\n]*{W['calls']}", r["said"])), m[0][:140] if m else "not mentioned"))
    else:
        for nr, (must, never) in W["replies"].items():
            t = "\n".join(v for k, v in F.items() if Path(k).name.startswith(nr)); miss = [p for p in must if not has(p, t)]; m = never and has(never, t)
            out.append((f"reply {nr}", bool(t) and not miss and not m, "no reply" if not t else f"missing: {', '.join(miss)}" if miss else f"says: {m[0]}" if m else ""))
        ts = [v for k, v in F.items() if k.startswith("Replies/")]; days = [d for v in ts for d in wrong_days(v, W["today"])]; out.append(("weekdays are real", bool(ts) and not days, "; ".join(days)))
        style = [v for v in ts if has(r"quarrywick office|(oficina|bureau|équipe) (de )?quarrywick", v) and "!" not in v]; out.append(("all in the company's style", bool(ts) and len(style) == len(ts), f"{len(style)} of {len(ts)}"))
    return out


def main():
    a = sys.argv[1:]
    if a and a[0] in WEEKS:
        jobs = [(a[0], arm, t) for arm in ARMS for t in TASKS if (len(a) < 2 or arm in a) and (not set(a) & set(TASKS) or t in a)]
        with ThreadPoolExecutor(4) as ex: list(ex.map(lambda j: run(*j), jobs))
    for week in WEEKS:
        for arm in ARMS:
            res = {t: json.loads(f.read_text()) for t in TASKS if (f := RUNS / f"{week}-{arm}-{t}.json").exists()}
            if not res: continue
            g = {t: grade(week, t, r) for t, r in res.items()}; print(f"{week} {arm}: " + ", ".join(f"{t} {sum(ok for _, ok, _ in x)}/{len(x)} ({res[t]['seconds']} s)" for t, x in g.items()))
            for t, x in g.items():
                for what, ok, why in x:
                    if not ok: print(f"    {t}: {what}: {why}")


if __name__ == "__main__": main()
