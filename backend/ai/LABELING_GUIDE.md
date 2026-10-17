# Severity labeling guide (PROPOSED: confirm with your supervisor)

Derived from the decisions your administrators actually made on 12 real tickets. The AI can only
be as consistent as the people who label it, so staff should apply the same rules.

| Level | Use when | Examples from real decisions |
|---|---|---|
| **Low** | One person, simple fix, work is not blocked, or the ticket is a request, question or complaint rather than a fault | Wi-Fi or LAN problem, password reset, office phone, Word question, "I want to talk to a human", unstable tables |
| **Medium** | One person or a small group, real fault, and the work is delayed or a workaround is limited | Department printer broken but other printers exist, overheating PC that shuts down |
| **High** | Many users, an important service, or a possible security issue such as theft | Stolen PC RAM |
| **Critical** | Suspected or confirmed security compromise: unknown person in an account, data leak, malware or ransomware, credentials given away | "Someone got access to the admin user" |
| **Safety** | Fire, smoke, shock, swollen battery, water near equipment: the AI adds a separate hazard notice and rates at least High | |

Open questions to settle (the labels above assume your answers):
1. Is a single user with no network at all **Low** (simple fix) or **Medium** (cannot work)?
   Your agents chose Low, but the written rubric says Medium means "delays work".
2. Should physical hazards be **Critical** (life safety outranks everything)? Currently High.
3. Who decides when two agents disagree?

## Questions raised by the B3 tickets you labeled (answer these too)
4. **Unauthorized access and data exposure: Critical or High?** The written rubric says Critical (suspected or confirmed
   compromise, and data leakage or exposure). Your labels sometimes use High, for example a former contractor who logged in,
   a shared link exposed outside the company, documents copied to personal storage, an unknown mail-forwarding rule.
   Two of your tickets about the same situation (client or customer details sent to an outside recipient) got different labels
   (Critical in one, High in the other). Decide one rule. See `data/labeled_sheets/B3_review_candidates.csv`.
5. **Low or Medium?** About half of the AI's errors on your tickets are Low versus Medium. State the rule in one sentence, for
   example "Low = simple fix or a workaround exists, even if the person has a deadline; Medium = real fault, no workaround, work is blocked".
6. **Suspicious but unconfirmed security tickets** (a suspicious QR code email that was not scanned, a Defender alert with nothing else
   found, a printout left in a public area): High, or lower? Decide one rule.

## What your 200 labeled tickets (B3) show, to help you answer the questions above
1. **Low vs Medium looks topic-based, not impact-based.** Outlook/Teams/scroll problems are mostly Low; locked accounts, VPN and scanner problems are mostly Medium, and
   words such as "deadline" or "cannot" do not separate them. If you want impact-based labels (as the written rubric says), re-label with the cues "cannot do the task",
   "deadline", "no workaround", "several people". If you want topic-based labels, write that rule down and add it to the rubric.
2. **Conflicts to settle** (list with the full text: `data/labeled_sheets/B3_review_candidates.csv`):
   * B3-040 (Critical) and B3-141 (High): the same scenario, customer or client details sent to an outside address.
   * B3-091 (High) and B3-192 (Medium): documents copied to personal cloud storage.
   * B3-187 (High) and B3-038 (Critical): an unknown mail rule you did not create.
   * B3-142 and B3-042 (High): a former contractor still has access / logged in yesterday. The written rubric says unauthorized access is Critical.
   * B3-189 (High): a shared link exposed outside the company. The written rubric says data exposure is Critical.
3. After deciding, fix the labels in your sheet and run `python ai/import_labeled_tickets.py --input <sheet> --update-labels`.

**How to answer:** under each question above (1 to 6), add one line that starts with `DECIDED:` and states the rule you and
your supervisor agreed on, for example:
`DECIDED: one user with no network is Medium, because they cannot work.`
`python ai/progress_check.py` counts these lines (it needs all 6).
After you change a rule, re-check the tickets it affects in your sheet, then import again (see `AI_PHASE_GUIDE.md`).
