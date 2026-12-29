# Office assistant for Claude Cowork

A plugin that teaches Claude how one company works. Quarrywick Tent Rentals does three jobs with it every week: the Monday report as a Word file, the emails for late invoices, and replies to customers. Claude reads and writes, small scripts count, and nothing is sent without a person.

This is a demo. The company, its customers and all data are made up. [See what it wrote, next to Claude without the plugin](https://adnaneautomations.com/demos/cowork-office-assistant/).

The plugin running in Claude on the web, with the sample folder attached:

![Claude with the plugin: the request, the answer, and the Word file next to it](public/in-claude.png)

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
| | December week | January week, kept aside | Time for all six jobs |
|---|---|---|---|
| Claude alone, only the files | 11 of 27 | 9 of 21 | 13 min |
| Claude with the rules as a handbook in the folder | 26 of 27 | 21 of 21 | 12 min |
| Claude with this plugin | 27 of 27 | 20 of 21 | 6 min |

The total of late money in the December report, asked four times: with the handbook $11,473.50, $9,388.50, $9,370, $9,370. With the plugin $10,051, $10,051, $10,051, $10,051.
<!-- end -->

What this shows, and what it does not:
- **Claude alone does not know the company's rules**, so many of its misses are not mistakes. In its replies it usually said that it would check. In the report it noticed an urgent email in the inbox, which the plugin's report does not cover. But it put a gate code and a colleague's migraine into a report for the whole team.
- **A good handbook in the folder is as right as the plugin.** If you do a job once, that is enough. The plugin needs about half the time, counts the same way each time, and works in every folder.
- **The totals differ because "late" can be read in several ways**, for example with or without a payment plan. One total was simply wrong: it ignored payments that had already arrived. A script reads the rule the same way each week.
- **The plugin made one mistake in the kept-aside week.** The amount was right, but it wrote "$4 each way" where the rule says once. The rule is clearer now, and the score above is from before.
- **The report was right each time, the chat message was not.** In three of four December runs Claude wrote in the chat that the $10,051 includes the disputed $2,210. It does not. The script now says this in its output.
- The grader was corrected after the first runs. It had marked right answers as wrong, such as "$1990" without a comma or a Spanish signature.
- Each job ran once per week and version, on small made-up files, in Claude Code with Claude Sonnet 5, which loads the same plugin format. Results in your company will differ.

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
