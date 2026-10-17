# Ticket generator prompt (copy everything inside the box into ChatGPT / Claude / Gemini)

Why this prompt is built the way it is:
* The AI writes tickets but **does not label them**. YOU label them. Labels from the same AI that wrote the
  tickets would make your test look easier than reality (that is exactly what inflated the first 95%).
* Variety is requested by *topic and style*, not by severity, so the AI cannot hide an answer in the wording.
* Run it about 10 times with a different "Focus" line each time, and paste every answer into one spreadsheet.

---

```
You are helping me build a test set for an IT helpdesk ticket classifier. Write realistic support tickets the
way real employees write them. DO NOT include severity, priority, urgency labels, or categories anywhere in
your output. I will label them myself.

Company context: a mid-sized company with Windows laptops, Microsoft 365 (Outlook, Teams, OneDrive), a VPN,
shared network drives, a ticketing portal, printers and scanners, desk phones, an ERP and a CRM, a public
website and customer portal, offices in three cities, and some remote workers.

Focus for this batch (give extra weight to this, but keep the topic mix below): {FOCUS}

Write {50} tickets. Output ONLY a CSV with a header row and exactly these three columns:
scenario,title,description
- scenario: a unique id for this batch, like B3-001, B3-002 ...  (every ticket is its own situation)
- title: 2 to 10 words, as the employee would type it (sometimes lowercase, sometimes sloppy)
- description: 1 to 4 sentences, as the employee would write it
Put every field in double quotes. No extra commentary before or after the CSV.

Topic mix for 50 tickets (this is about the TOPIC, not how serious it is):
- accounts, passwords, lockouts, MFA problems: 5
- email, Outlook, Teams, calendar, meetings: 5
- network, Wi-Fi, VPN, internet access: 5
- hardware: laptop, monitor, keyboard, mouse, docking station, battery, charger: 5
- printers, scanners, desk phones: 3
- software: installs, licences, crashes, slowness, updates: 6
- shared drives, files, permissions, backups, accidental deletion: 3
- business systems failing for many people (ERP, CRM, website, portal, intranet, door access): 4
- REAL security incidents (clicked a phishing link and typed a password, someone else in an account, ransomware or
  malware, data sent to the wrong person or left public, lost or stolen device with company data, a former
  employee still having access, suspicious remote access): 6
- security-WORDS-BUT-NOT-AN-INCIDENT (reporting a phishing email without clicking, security training, policy
  questions, antivirus scan clean, false alarms, "how do I report a breach"): 3
- physical safety or environment (smoke, burning smell, sparks, swollen battery, water leak near equipment,
  overheating) AND harmless look-alikes (firewall rules, fire drill, smoke test in software, burning a DVD): 2
- requests, questions, complaints, facilities (new starter setup, how-to, broken chair, noisy air conditioning): 3

Style variety (apply across the 50):
- about 20% very short (a title and under 10 words), 50% medium, 30% longer with details
- about 15% with typos or grammar mistakes
- about 10% angry, panicked, or in capitals
- about 10% vague ("it doesn't work", "something is wrong with my pc")
- about 10% written by non-native English speakers
- some say how many people are affected (just me / my team / the whole floor / everyone), some do not
- some mention a deadline or a workaround, some do not
- about 10% genuinely ambiguous, where reasonable people could disagree on how serious it is

Hard rules:
- every ticket must describe a DIFFERENT situation; no two may be paraphrases of each other
- many tickets should be boring and ordinary; do not make everything dramatic
- no real people, companies, email addresses, phone numbers, passwords, or ticket numbers
- do not copy or closely imitate any example I have given you in earlier messages
```

Focus lines to rotate (one per run): finance department / warehouse and shipping / call centre agents / remote workers /
executives and assistants / new employees in their first week / night shift / sales team / HR and payroll /
IT staff themselves.

---

# After you get the CSV

1. Paste each answer into ONE spreadsheet (Excel or Google Sheets). Keep the header once.
2. Add a column named `label`. Fill it in yourself with Low, Medium, High or Critical, using `../LABELING_GUIDE.md`.
   * Tip: set the column to a dropdown list (Excel: Data > Data Validation > List: Low,Medium,High,Critical).
   * Tip: label in one sitting, about 100 tickets per 30 minutes. Do not look at any AI's opinion first.
   * When you cannot decide, pick the lower level unless it could be a security compromise; then pick the higher.
3. Save as CSV (UTF-8) and run: `python ai/import_labeled_tickets.py --input my_sheet.csv --dry-run`
   (see `../AI_PHASE_GUIDE.md`, step 3).

---

# Optional: AI second opinion, used ONLY to catch your mistakes (never as the truth)

Do this AFTER you have labeled everything. Paste the severity guide plus the tickets (without your labels) into a
different AI and use this prompt:

```
Label each ticket below as Low, Medium, High or Critical using these rules:
- Low: one person, simple fix, work not blocked; or a question, request, or complaint rather than a fault
- Medium: one person or a small group, a real fault that delays work, limited workaround
- High: many users, an important service down, or a possible security issue such as theft
- Critical: suspected or confirmed security compromise (unknown person in an account, data leak or exposure,
  malware or ransomware, credentials given away)
- If there is fire, smoke, shock, a swollen battery, or water near equipment, label it at least High.
Return ONLY a CSV with columns: scenario,label2. Do not explain.
```

Add the result as a `label2` column (match on `scenario`). The importer will report agreement, keep only tickets where
you and the AI agree, and write the rest to `data/labeling_disagreements.csv`. Decide each disagreement yourself, put
your decision in `label`, **delete the `label2` column**, and import again.
