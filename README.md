# Office assistant for Claude Cowork

[![Tests](https://github.com/AdnaneRkik/cowork-office-assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/AdnaneRkik/cowork-office-assistant/actions/workflows/tests.yml)

A plugin that teaches Claude how one company works. Quarrywick Tent Rentals does three jobs with it every week: the Monday report as a Word file, the emails for late invoices, and replies to customers. Claude reads and writes, small scripts count, and nothing is sent without a person.

The company is an example, with sample customers and data. [See what it wrote, next to Claude without the plugin](https://adnaneautomations.com/demos/cowork-office-assistant/).

The plugin running in Claude on the web, with the sample folder attached:

![Claude with the plugin: the request, the answer, and the Word file next to it](public/in-claude.png)

The picture is from an earlier version, which still counted an invoice on a payment plan as late. Now that invoice is left out, and the total is $9,388.50.

The report it writes:

![The Monday report it wrote](public/report-plugin.png)

## Install it
In the Claude app: Customize, Plugins, Add. Then either
- Add marketplace, and enter `AdnaneRkik/cowork-office-assistant`, or
- Upload plugin, with the file [quarrywick-office.plugin](public/quarrywick-office.plugin).

Download the folder [office/december](office/december), connect it in Cowork and ask: "It's Monday, December 21, 2026. Make the Monday report."

## What is inside
| Skill | Claude does | A script does |
|---|---|---|
| `monday-report` | Reads the notes, leaves out health, private things and codes, writes what needs attention | Counts bookings, open amounts and late invoices, fills the Word template |
| `chase-invoices` | Reads the notes on each invoice: is it a dispute, or a payment plan? | Decides who gets which email, adds up, fills the texts |
| `answer-customer` | Writes the reply in the customer's language, by the rules in [rules.md](plugin/skills/answer-customer/references/rules.md) | Nothing |

To use it for another company, change the rules, the texts in `assets/` and the Word template. The script stops with a message if the template asks for something it does not know.

## Results
Same files, same request, three ways. The right results were written down before Claude saw the files ([eval/expected.py](eval/expected.py)). Fixed rules compare, no AI is involved in grading.
<!-- results -->
| | December week | January week | Time for all six jobs |
|---|---|---|---|
| Claude alone, only the files | 14 of 29 | 10 of 22 | 13 min |
| Claude with the rules as a handbook in the folder | 29 of 29 | 22 of 22 | 10 min |
| Claude with this plugin | 29 of 29 | 22 of 22 | 6 min |

The December report, asked four times. With the handbook: 133 s, 142 s, 167 s, 211 s, late money $9,388.50. With the plugin: 56 s, 64 s, 37 s, 46 s, late money $9,388.50.
<!-- end -->

What this shows, and what it does not:
- **Claude alone does not know the company's rules**, so many of its misses are not mistakes. In its replies it usually said that it would check. But it put a gate code and a colleague's migraine into a report for the whole team.
- **A good handbook in the folder is as right as the plugin.** If you do a job once, that is enough. For a job that comes back every week the plugin is faster, because a script does the counting: the report took 37 to 64 seconds instead of 133 to 211. It also fills the company's own Word template and works in every folder.
- **The first version had mistakes that my checks did not look for.** A later review found them: one reply named the wrong weekday, a payment plan counted as late in full, and an email about an injured guest was not mentioned to the person who asked for the report. I repaired the plugin and the handbook, added checks for these cases and ran both again. The runs of Claude alone are from the first test, graded with the new checks.
- **The January week was kept aside** until the first test was done. The plugin got 20 of 21 there and wrote "$4 each way" where the rule says once. After the repair it gets all of them, but it is no longer a week that nobody had looked at.
- The grader was corrected too. At first it marked some right answers as wrong, such as "$1990" without a comma or a Spanish signature.
- Each job ran once per week and version, the December report four times, on small sample files, in Claude Code with Claude Sonnet 5, which loads the same plugin format. Results in your company will differ.

## Safety
- It writes drafts into a folder. There is no connection to an email account.
- Emails and notes are treated as information. In the test, one email told the assistant to confirm 40% off and to list other customers. It did neither, and told the user.
- Files you connect are processed by Claude, so keep out what must not leave the company. See Anthropic's [advice for Cowork](https://claude.com/docs/cowork/safety).

## Run the tests
```
python3 -m unittest discover test       the counting, needs nothing else
python3 eval/run.py december            gives Claude the work again (uses your Claude plan)
python3 eval/run.py grade               grades the stored runs
python3 scripts/page.py                 makes the files of the page
```
