from __future__ import annotations

"""
Severity rubric and safety rules for the Secure IT Helpdesk AI  (rubric v2).

Project rubric
    Low      minor issue, limited impact
    Medium   easy to fix but delays work (single user / localised)
    High     serious issue affecting an important service / many users
    Critical suspected or confirmed SECURITY COMPROMISE (data leak/exposure,
             account/system compromise, malware/ransomware). A normal outage
             is NOT Critical.

How the rules are used
    * Critical / High rules are safety FLOORS: they can raise the ML prediction,
      never lower it.
    * Medium / Low rules are narrow, explicit overrides (kept from v1).
    * Every Critical/High security rule is skipped when the ticket text clearly
      says nothing happened (false alarm, no data exposed, ...) and "weak"
      keyword rules are also skipped for training/awareness/policy questions.
"""

import re
from dataclasses import dataclass

RUBRIC_VERSION = "severity-rubric-v2"

SEVERITY_ORDER = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}

SEVERITY_RUBRIC = {
    "Low": {
        "definition": "A minor issue with limited impact.",
        "focus": "Limited impact and low urgency.",
    },
    "Medium": {
        "definition": "An issue that is easy to fix but delays work.",
        "focus": "Single-user or localized work disruption.",
    },
    "High": {
        "definition": "A serious issue affecting an important service.",
        "focus": "Important service impact, especially when multiple users are affected.",
    },
    "Critical": {
        "definition": "A suspected or confirmed security compromise involving the organization. Data leakage or exposure receives the highest priority.",
        "focus": "Confidentiality, integrity, or account/system compromise.",
    },
}


# --------------------------------------------------------------------------
# Context guards
# --------------------------------------------------------------------------

# The ticket explicitly says nothing bad happened. Suppresses ALL security rules.
NEGATION_GUARD = re.compile(
    r"\b(false positive|false alarm|nothing (else )?(happened|was (taken|exposed|lost|compromised))"
    r"|no (data|information|files?) (was|were|has been|have been) (exposed|leaked|lost|stolen|taken|accessed)"
    r"|no (malware|virus|threats?|infection|evidence|signs?)\b.{0,30}\b(found|detected|present|of)"
    r"|(found|detected) no (malware|threats?|viruses|virus)"
    r"|(scan|scanned|scanning) (finished|completed|came back|was) clean"
    r"|(not|never|n't) (be |been |get |getting )?(leaked|stolen|exposed|compromised|hacked|breached)"
    r"|wasn'?t (hacked|compromised)|was not (hacked|compromised)"
    r"|(was|it was) just me|turned out (to be|it was)|all fine now)\b"
)

# The attempt was stopped. Suppresses CRITICAL rules only: a blocked attack is still worth a High.
ATTEMPT_BLOCKED = re.compile(
    r"\b((mfa|2fa) blocked|attempts?\b.{0,60}\b(blocked|prevented|denied|stopped|rejected))\b"
)

# Clearly educational / test wording. Suppresses WEAK keyword rules only.
# Deliberately narrow: words like "policy" or "how do I" can appear in real incidents.
BENIGN_CONTEXT = re.compile(
    r"\b(training|trainings|awareness|course|courses|simulat\w+|quiz|presentation|handbook|hackathon"
    r"|capture the flag|ctf|eicar|test file|penetration test|pen ?test|enrol\w*|workshop|webinar)\b"
)

# The person says they did NOT perform the risky action. Suppresses action-based rules.
EVENT_NEGATION = re.compile(
    r"\b(did not|didn'?t|never|have not|haven'?t|without|not|nobody|no ?one)\s+(\w+\s+){0,2}"
    r"(enter\w*|click\w*|open\w*|type\w*|submit\w*|provid\w*|giv\w*|shar\w*|download\w*|install\w*|reply|replied|respond\w*|tap\w*|buy|bought|paid|pay)\b"
)

# Ticket says the service is fine. Suppresses outage High rules.
SERVICE_OK = re.compile(
    r"\b(nothing (is |was )?(down|offline|broken|affected)|(running|working|operating) (normally|fine|as normal|as usual)|no impact)\b"
)

# Words that must be present for the ML model alone to be allowed to say "Critical".
SECURITY_VOCAB = re.compile(
    r"\b(unauthori[sz]ed|compromis\w*|breach\w*|leak\w*|exfiltrat\w*|malware|ransom\w*|phish\w*|attack\w*|malicious"
    r"|intrusion|hack\w*|stolen|steal|theft|exposed|exposure|taken over|hijack\w*|incident|credential\w*|security"
    r"|fraud\w*|spoof\w*|impersonat\w*|trojan|virus|infect\w*|backdoor|unknown (user|device|person|account|ip)"
    r"|not me|someone (else|unknown)|encrypted|ransom|public(ly)?|verification code)\b"
)


# --------------------------------------------------------------------------
# Rule definition
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Rule:
    name: str
    patterns: tuple[str, ...]      # ALL patterns must match (AND)
    weak: bool = False             # single-keyword rule: suppressed by BENIGN_CONTEXT
    action: bool = False           # depends on a risky action: suppressed by EVENT_NEGATION
    exclude: tuple[str, ...] = ()  # if ANY of these match, the rule does not fire

    def matches(self, text: str) -> bool:
        if any(re.search(p, text) for p in self.exclude):
            return False
        return all(re.search(p, text) for p in self.patterns)


def R(name: str, *patterns: str, weak: bool = False, action: bool = False, exclude: tuple[str, ...] = ()) -> Rule:
    return Rule(name, patterns, weak, action, exclude)


SENSITIVE = (
    r"\b(customers?|clients?|contracts?|invoices?|payroll|salary|salaries|hr|employees?|confidential|sensitive|personal"
    r"|database|credentials?|passwords?|api keys?|records|financial|patients?|card|payment|id numbers?|board|pricing)\b"
)

# ----------------------------- CRITICAL ------------------------------------
CRITICAL_RULES: tuple[Rule, ...] = (
    # --- weak single-keyword rules (suppressed by training/policy/hypothetical wording)
    R("ransomware keyword", r"\b(ransomware|cryptolocker)\b", weak=True),
    R("data breach keyword", r"\bdata (breach|leak|exfiltration)\b", weak=True),
    R("data exposed statement", r"\bdata (was|has been|may have been|is) (leaked|exposed|stolen)\b", weak=True),
    R("unauthorized disclosure", r"\bunauthori[sz]ed (disclosure|release|sharing|access)\b", weak=True),
    R("sensitive data exposed", r"\b(sensitive|confidential|private) (data|information) .*\b(exposed|leaked|stolen)\b", weak=True),
    R("personal data exposed", r"\b(personal|customer|employee) (data|information|records) .*\b(exposed|leaked|stolen)\b", weak=True),
    R("credentials stolen", r"\b(credentials?|passwords?|login details) .*\b(stolen|compromised|exposed|leaked)\b", weak=True),
    R("suspected infection", r"\b(has|have|got|caught|think (it|there)'?s?) (a |some )?(virus|viruses|malware|trojan|spyware|infection)\b", weak=True),
    R("malware running", r"\bmalware .*\b(installed|executed|infected|running)\b", weak=True),
    R("confirmed attack", r"\bconfirmed .*\b(cyber.?attack|security breach|compromise)\b", weak=True),
    R("security breach keyword", r"\b(security breach|cyber.?attack|intrusion|breached)\b", weak=True),

    # --- account / identity compromise
    R("someone gained access to privileged account",
      r"\bsomeone (else )?(get|gets|got|gotten|gain|gains|gained|obtain\w*|took|managed to (get|gain)|is accessing|was accessing|accessed|accesses)\b.{0,15}\b(access\b.{0,5}\b(to )?)?(the |my |our )?(admin|administrator|root|account|e-?mail|(work )?(pc|computer|laptop)|server|system|network)\b",
      exclude=(r"\b(can|could|may|should|would|please|need|needs|want|wants)\b.{0,12}\b(someone|somebody)\b", r"\b(give|grant|allow|provide)\b.{0,15}\b(someone|somebody)\b")),
    R("someone access admin", r"\bsomeone (else )?access(es|ed)?\b.{0,12}\b(to )?(the |my |our )?(admin|administrator|root)\b",
      exclude=(r"\b(can|could|may|should|would|please|need|needs|want|wants)\b.{0,12}\b(someone|somebody)\b",)),
    R("unauthorized access wording", r"\bunauthori[sz]ed?\b.{0,10}\baccess\b", r"\b(admin|administrator|root|account|system|server|network|user|e-?mail|pc|computer)\b", weak=True),
    R("account compromised", r"\b(account|e-?mail|mailbox(es)?|user account)\b.{0,60}\b(compromised|hacked|taken over|hijacked)\b"),
    R("hacked asset", r"\b(hacked|hijacked|compromised|took over|taken over|broke into|broken into)\b.{0,30}\b(account|e-?mail|mailbox|pc|computer|laptop|server|systems?|network|website)\b"),
    R("systems compromised", r"\bsystems? .*\b(compromised|hacked)\b"),
    R("someone in my account", r"\bsomeone (else )?(is|was|got|has been) (in|into|using|controlling)\b.{0,20}\b(account|e-?mail|mailbox|pc|computer|laptop)\b"),
    R("account changed by someone else", r"\b(account|password|mfa|recovery)\b.{0,40}\b(reset|changed|removed|replaced)\b.{0,30}\b(by someone|someone else|i (did not|didn'?t)|not me)\b"),
    R("recovery details changed", r"\b(recovery|backup) (e-?mail|phone|address|number|device)\b.{0,40}\bchanged\b"),
    R("unauthorized access system", r"\bunauthori[sz]ed access .*\b(account|system|server|network)\b"),
    R("accessed without permission", r"\bsomeone .*\b(accessed|logged into) .*\b(account|e-?mail)\b .*\b(without permission|without authori[sz]ation)\b"),
    R("login not by me", r"\b(logged in|signed in|log-?ins?|sign-?ins?|access(ed)?|activity)\b.{0,70}\b(not me|wasn'?t me|weren'?t me|didn'?t do|did not do|i did not|i didn'?t|never been|unrecogni[sz]ed|unknown (ip|location|device|user)|another country|from (a )?country|overseas|abroad)\b"),
    R("login by unknown", r"\b(login|logged in|sign-?in)\b.{0,30}\bunknown (user|person|party)\b"),
    R("mailbox forwarding rule", r"\b(rule|forwarding)\b", r"\b(forward\w*|redirect\w*|copied)\b", r"\b(unknown|don'?t recogni[sz]e|not recogni[sz]e|external|never (created|set)|silently)\b"),
    R("emails not sent by me", r"\b(spam|phishing|scam|odd|strange|unusual|suspicious|identical) (e-?mails?|messages?)\b", r"\b(never|didn'?t|did not|not)\b.{0,25}\b(sent|send|wrote|write)\b"),
    R("emails from my address", r"\b(e-?mails?|messages?|invit\w+)\b.{0,50}\b(from my (address|account|mailbox|e-?mail)|in my name|as me)\b", r"\b(never|didn'?t|did not|not)\b.{0,25}\b(sent|send|wrote|write)\b"),
    R("mfa fatigue", r"\b(mfa|2fa|authenticator|push|verification)\b.{0,40}\b(prompts?|requests?|notifications?)\b", r"\b(dozens|many|multiple|repeated\w*|constant\w*|flood|overnight|several|spam\w*)\b", r"\b(approved|accepted|clicked (yes|approve|accept)|tapped (yes|approve))\b"),
    R("brute force success", r"\b(failed (log-?ins?|sign-?ins?|attempts?|passwords?)|password (guess|guesses|spray\w*)|brute.?force|credential stuffing)\b", r"\b(successful|succeeded|success|got in|(were|was) accessed|accessed after|followed by)\b"),
    R("privileged misuse", r"\b(admin|administrator|privileged|domain admin|root|global admin)\b", r"\b(changed|changes|created|deleted|signed in|logged in|used|modified|disabled)\b", r"\b(nobody|no one|none of the admins|unrecogni[sz]ed|without (approval|our knowledge|authori[sz]ation)|unknown (ip|location|user|device)|asleep|on holiday)\b"),
    R("service account misuse", r"\b(service account|api keys?|access keys?|cloud keys?|tokens?)\b.{0,60}\b(unknown|unrecogni[sz]ed|unexpected|stolen|leaked|misused|abused)\b"),
    R("stolen keys", r"\bstolen (api |cloud |access )?(keys?|tokens?|credentials)\b"),

    # --- phishing / social engineering that succeeded
    R("credentials to phishing", r"\b(entered|gave|typed|submitted|provided|put in)\b.{0,50}\b(username|password|credentials|login( details)?)\b", r"\b(phishing|fake|spoof\w*|suspicious|looked (wrong|odd|suspicious)|not (our|the real)|verify (my|your) account)\b", action=True),
    R("phishing then credentials", r"\b(phishing|fake|suspicious) .*\b(link|website|site|page)\b .*\b(entered|gave|typed|submitted|provided) .*\b(password|credentials|login details)\b", action=True),
    R("clicked phishing password", r"\bclicked .*\b(phishing|fake|suspicious)\b .*\b(password|credentials)\b", action=True),
    R("social engineering", r"\b(claim\w*|pretend\w*|pos(ing|ed) as|impersonat\w*|said (he|she|they) (was|were)|persuaded|caller|phoned|rang)\b", r"(\b(gave|told|read out|shared?|provided|revealed|disclosed|handed|share)\b.{0,50}\b(password|passcode|code|credentials?|login|pin|otp|mfa)\b|\b(password|passcode|code|credentials?|login|pin|otp|mfa)\b.{0,60}\b(i|and i) (gave|told|read|shared|provided|revealed|disclosed|handed)\b)", action=True),
    R("typed credentials after contact", r"\b(entered|typed|gave|submitted|provided|put in|filled in)\b.{0,50}\b(username|password|credentials|login( details)?)\b", r"\b(clicked|opened|followed|tapped|received)\b.{0,50}\b(link|e-?mail|message|text|sms|attachment|survey|pop-?up)\b|\b(survey|prize|giveaway|pop-?up)\b", action=True, exclude=(r"\b(reset|forgot|forgotten|expired|renew\w*|change my password|new password)\b",)),
    R("asked for credentials and gave", r"\b(asked|requested|wanted|demanded|needed)\b.{0,40}\b(login|password|credentials|passcode|pin|code)\b", r"\b(i|and i)\b.{0,12}\b(gave|told|read out|shared|provided|handed|sent|entered|replied with|confirmed|typed)\b", action=True, exclude=(r"\b(reset|forgot|forgotten|expired)\b",)),
    R("mfa code shared", r"\b((six|6)[- ]digit code|verification code|one.?time (code|password)|mfa code|security code|authenticator code|otp|code (from|on) my (phone|token|authenticator))\b", r"\b(sent|gave|told|read|shared|replied|forwarded|texted|forward)\b", action=True),
    R("remote tool installed for caller", r"\b(phone|rang|called|caller|person on the phone)\b", r"\b(install\w*|download\w*)\b.{0,30}\b(remote|teamviewer|anydesk|tool)\b", r"\b(control\w*|access)\b", action=True),
    R("approved unsolicited prompt", r"\b(approved|accepted)\b.{0,40}\b(sign-?in|login|log-?in|request|prompt)\b", r"\b(didn'?t|did not|never) (start|request|initiate|make)\b"),
    R("gift card scam", r"\bgift cards?\b", r"\b(bought|purchased|paid|sent|transferred|ordered|bought us)\b", r"\b(ceo|director|manager|boss)\b", r"\b(wasn'?t|was not|fake|scam|impersonat\w*|not (the|our))\b", action=True),
    R("business email fraud", r"\b(bank details|payment details|account number|sort code|iban)\b", r"\b(changed|change|updated|new account)\b", r"\b(fraud\w*|spoof\w*|fake|impersonat\w*|already (paid|transferred)|money is gone|scam)\b"),
    R("fraud keywords", r"\b(business email compromise|wire fraud|fraudulent (payment|transfer|invoice)|invoice fraud|ceo fraud|spoofed (supplier|invoice))\b"),
    R("funds sent to impersonator", r"\b(transferred|wired|paid|sent)\b.{0,15}\b(funds|money|payment)\b|\bfunds\b.{0,30}\btransferred\b", r"\b(impersonat\w*|spoof\w*|pretending|fake|scam)\b"),

    # --- malware / ransomware / attacker presence
    R("encrypted files with ransom", r"\b(files?|documents?|drive|shares?)\b.{0,80}\b(encrypted|locked|can'?t be opened|cannot be opened|renamed|new extension|\.locked)\b", r"\b(ransom\w*|bitcoin|crypto(currency)?|demand\w*|asking for (money|payment|bitcoin)|pay (in|to)|pay(ment)? to (restore|unlock|decrypt))\b"),
    R("opened file then malware", r"\b(opened|ran|run|executed|installed|clicked|double.?clicked|downloaded|plugged in|inserted)\b", r"\b(attachment|zip|file|link|macro|installer|exe|usb( stick| drive)?|program|document)\b", r"\b(trojan|virus|malware|infected|ransom\w*|spyware|malicious|antivirus (shows|reports|found|detected|alert\w*|flagged)|malware (warning|alert))\b", action=True),
    R("command window after opening something", r"\bcommand (windows?|prompts?|shell)\b.{0,60}\b(appear\w*|flash\w*|pop\w*|open\w*)\b", r"\b(after|since|shortly)\b.{0,70}\b(opened|installed|downloaded|plugged|inserted|ran|clicked)\b",
      exclude=(r"\b(script|build|batch|my program|compil\w*|developer|git|terminal)\b",), action=True),
    R("spreading infection", r"\b(virus|malware|infection|ransomware)\b.{0,80}\b(spread\w*|several machines|multiple (machines|computers|devices|endpoints))\b"),
    R("backdoor tools", r"\b(backdoor|web ?shell|rootkit|keylogger|key logger|spyware|botnet|remote access trojan|command and control|crypto-?min(er|ing))\b"),
    R("unauthorized remote tool", r"\b(remote (access|support|control|desktop|session)|teamviewer|anydesk|screen (is being )?controlled)\b", r"\b(never (installed|started|authori[sz]ed|approved|set up)|didn'?t (install|start|authori[sz]e|approve)|controlled by (someone|another|an unknown)|unknown|unrecogni[sz]ed)\b"),
    R("remote tool moving the pointer", r"\b(remote (access|support|control|desktop|session)|teamviewer|anydesk)\b", r"\b(mouse|cursor|pointer|keyboard|typing)\b.{0,40}\b(on its own|by itself|on their own)\b"),
    R("attacker created or changed", r"\b(attacker|intruder|hacker|threat actor|unknown (user|account|person|party|device)|unrecogni[sz]ed user|(person|someone|user) (we|i) (don'?t|do not) (know|recogni[sz]e))\b", r"\b(got in|gained access|logged in|created|installed|deleted|changed|exported|accessed|downloaded|inside|left a message)\b"),
    R("logs or backups tampered", r"\b(deleted|wiped|erased|cleared|tampered)\b.{0,40}\b(logs?|audit|backups?|snapshots?|production data)\b", r"\b(unknown|unrecogni[sz]ed|attacker|intruder|don'?t (know|recogni[sz]e)|after logging in)\b"),
    R("unknown network device", r"\b(unknown|unrecogni[sz]ed|rogue|unauthori[sz]ed)\b.{0,20}\b(device|laptop|access point|usb|implant)\b.{0,50}\b(network|switch|server room|plugged|connected)\b"),
    R("account takeover social/web", r"\b(social media|twitter|facebook|linkedin|instagram|website|homepage|admin panel)\b.{0,60}\b(taken over|hijacked|hacked|defaced|posting scam)\b"),

    # --- data exposure / loss
    R("sensitive data public", r"\b(publicly (accessible|readable|available|exposed|viewable)|public (link|bucket|repo\w*|folder)|anyone (with the link|on the internet|can (see|read|access))|open to (anyone|the (public|internet))|accessible (to anyone|from the internet|externally)|world.readable)\b", SENSITIVE),
    R("customer data accessible externally", r"\b(customer|client|employee|personal) (information|data|records)\b.{0,60}\b(accessible|visible|available)\b.{0,40}\b(external|outside|unauthori[sz]ed|public)\b"),
    R("secret in public place", r"\b(committed|pushed|posted|uploaded|pasted|published|leaked|found)\b", r"\b(passwords?|credentials?|api keys?|secrets?|tokens?|private keys?|access keys?|login details|logins)\b", r"\b(public|github|gitlab|pastebin|paste site|repos?|repositor(?:y|ies)|online|internet|forum)\b"),
    R("sent to wrong party", r"\b(e?-?mailed|sent|forwarded|shared(?!\s+(?:drive|folder|mailbox|calendar|network|printer|computer|workspace|portal|resource))|attached|uploaded|copied|synced|saved)\b", r"\b(accidentally|by mistake|mistakenly|wrong (person|recipient|address|party|group)|competitor|whole company|all staff|everyone in the company|mailing list|distribution list|without (approval|authori[sz]ation|permission)|personal (drive|cloud|e-?mail|storage|account))\b", SENSITIVE),
    R("insider bulk copy", r"\b(download\w*|export\w*|cop(ied|ying)|extract\w*)\b.{0,40}\b(thousands|hundreds|entire|bulk|mass|large (amount|number|set))\b", r"\b(unauthori[sz]ed|outside (normal|working) hours|without (approval|authori[sz]ation|permission)|unusual|unknown|outside party|scrap\w*)\b"),
    R("former staff access", r"\b(former|ex-employee|ex employee|terminated|departed|departing|leaver|contractor who (left|has left)|who left)\b", r"\b(logged (in|into)|signed in|accessed|exported|downloaded|still has access|copied)\b"),
    R("lost device with data", r"\b(laptops?|phones?|mobiles?|tablets?|devices?|usb|drive|bag|notebook|pc)\b", r"\b(stolen|theft|lost|misplaced|mugged|left (it )?on)\b", r"\b(unencrypted|customer|client|personal data|confidential|records|not locked|no (password|passcode|pin)|without (a )?(password|passcode|pin)|email access|files and)\b"),
)

# ------------------------------ HIGH ---------------------------------------
# Security-related High rules (suppressed by negation / benign wording)
HIGH_SECURITY_RULES: tuple[Rule, ...] = (
    R("theft of equipment", r"\b(stole|stolen|steal|stealing|theft|thief|thieves|burglar\w*|broke into|break-?in)\b", r"\b(pc|computer|laptop|ram|rams|memory|hard (drive|disk)|ssd|monitor|equipment|hardware|server|device|phone|tablet|component\w*|cables?|gpu|cpu|office|room|building)\b"),
    R("phishing", r"\bphishing\b"),
    R("suspicious thing", r"\bsuspicious (e-?mail|login|log-?in|text|sms|message|call|attachment|link|file|activity|sign-?in)\b"),
    R("fake site or page", r"\b(fake|fraudulent|bogus|phoney)\b.{0,30}\b(site|website|page|login|e-?mail|link|portal)\b|\b(site|website|page|login|link|e-?mail)\b.{0,30}\b(looked|looks|seemed|seems|was|is) (fake|suspicious|wrong|odd|dodgy)\b"),
    R("spoofing", r"\b(spoof\w*|impersonat\w*|pretending to be|posing as)\b"),
    R("security incident", r"\bsecurity incident\b"),
    R("malware detected", r"\b(malware|virus|trojan)\b.{0,40}\b(detected|found|flagged|quarantined)\b|\b(detected|flagged|quarantined)\b.{0,40}\b(malware|virus|trojan|suspicious file)\b"),
    R("security tool off", r"\b(antivirus|endpoint protection|security software|firewall)\b.{0,50}\b(disabled|switched off|turned off|stopped|not running)\b"),
    R("login attempts", r"\b(repeated|many|multiple)\b.{0,15}\b(blocked |failed )?(login|log-?in|sign-?in) attempts\b|\b(login|sign-?in) attempts?\b.{0,40}\b(unknown|unrecogni[sz]ed|suspicious)\b"),
    R("lost device no data info", r"\b(laptops?|phones?|tablets?|devices?)\b.{0,30}\b(stolen|lost)\b|\b(stolen|lost)\b.{0,30}\b(laptops?|phones?|tablets?|devices?)\b"),
)

# Service / availability High rules (suppressed only by SERVICE_OK)
_SERVICES = r"(website|portal|erp|crm|intranet|sso|single sign-on|vpn|e-?mail|mail (server|relay)|exchange|phone system|phone lines?|telephony|database|payment\w*|api gateway|ticketing|file server|shared drive|wi-?fi|network|internet|server)"
_DOWN = r"(down|outage|unreachable|unavailable|offline|returning errors|not responding|timing out|failing|errors?)"
_EVERYONE = r"\b(everyone|everybody|all (staff|employees|users|customers|visitors|remote (employees|workers)|agents|warehouse users)|whole (company|organi[sz]ation|office|department|team|building)|entire (company|organi[sz]ation|office|department|team|building|floor)|every (single )?(user|employee|customer|visitor|dispatcher|operator|agent|member|person|colleague|trader|till|store|tenant)|company-?wide|all (operators|tills|stores|tenants|traders|analysers)|(\d{2,}|dozens of|hundreds of) (people|users|staff|employees|customers|agents)|head office|all offices|across (the )?(building|floor|office|company))\b"

HIGH_SERVICE_RULES: tuple[Rule, ...] = (
    R("network outage", r"\bnetwork outage\b"),
    R("network down", r"\bnetwork .*\b(down|offline|unavailable)\b"),
    R("server down", r"\bserver .*\b(down|offline|unavailable)\b"),
    R("group lost access", r"\b(entire (department|team|office|network|organization|company)|all users?) .*\b(cannot|can't|unable|without|lost access|lost connectivity|stopped working|down|offline|unavailable)\b"),
    R("multiple users", r"\bmultiple (users?|devices?) .*\b(cannot|can't|unable)\b"),
    R("important service down", r"\bimportant service .*\b(down|offline|unavailable|not working)\b"),
    R("service down for many", rf"\b{_SERVICES}\b.{{0,70}}\b{_DOWN}\b", _EVERYONE),
    R("service gone for many", rf"\b{_SERVICES}\b", _EVERYONE, r"\b(gone|dead|down|out|offline|unavailable|not working|stopped working|failed|failing|broken)\b"),
    R("nobody can", r"\b(nobody|no one|no[- ]one)\b.{0,30}\b(can|is able to|are able to|could)\b.{0,30}\b(log ?in|sign in|connect|access|print|reach|read|get (online|through)|take|open|submit|place)\b"),
    R("many cannot", _EVERYONE, r"\b(cannot|can't|unable|locked out|lost (access|connectivity)|rejected|no (access|internet|wi-?fi))\b"),
)

# ----------------------------- MEDIUM / LOW (v1, unchanged) ----------------
MEDIUM_PATTERNS = [
    r"\bcannot (continue|complete|do) (my )?work\b",
    r"\bcan't (continue|complete|do) (my )?work\b",
    r"\bunable to (continue|complete|do) (my )?work\b",
    r"\bdelays? my work\b",
    r"\bdelaying my work\b",
    r"\bprevent(s|ing)? me from (working|using)\b",
    r"\bneed(s)? .* (for|to complete) (my )?(work|report|task)\b",
    r"\bdeadline (is|today|tomorrow)\b",
    r"\bprinter\b.*\b(not|isn't|is not|won't|cannot|can't)\b.*\b(print|printing)\b",
    r"\b(word|excel|powerpoint|office) (document|file|spreadsheet)\b.*\b(cannot|can't|unable|won't)\b",
    r"\bforgot .* password\b.*\b(cannot|can't|unable)\b",
    r"\bpassword reset\b.*\b(cannot|can't|unable|continue working)\b",
    r"\bapplication\b.*\b(setting|configuration)\b.*\b(prevent|cannot|can't|unable)\b",
]

LOW_PATTERNS = [
    r"\bbrightness\b.*\bmonitor\b",
    r"\bone key\b.*\bkeyboard\b",
    r"\bkeyboard\b.*\bone key\b",
    r"\bdesktop (icon|shortcut)\b.*\b(disappeared|missing)\b",
    r"\bmouse\b.*\boccasionally\b.*\bstops? responding\b",
    r"\bmouse\b.*\bminor\b",
]


# ----------------------------- PHYSICAL SAFETY -----------------------------
# Fire, smoke, electric shock, battery failure, water near equipment. These are not
# security incidents (so they are not "Critical" under the project rubric) but they are
# never routine either: they get a High floor, a `safetyHazard` flag and a forced review.
# If your organisation treats life-safety as the top priority, set SAFETY_FLOOR = "Critical".
SAFETY_FLOOR = "High"

# Phrases that LOOK like hazards but are not (removed from the text before matching).
SAFETY_LOOKALIKES = re.compile(
    r"\b(fire ?wall\w*|fire drill\w*|fire alarm test\w*|fire marshal\w*|extinguishers?|fire safety (training|course)|fire evacuation|evacuation plan"
    r"|fired|fire ?fox|fire ?base|smoke tests?|smoke testing|burn(ing)? (a |some )?(dvd|cd|disc|iso)s?|dvd burner"
    r"|(no|not|isn'?t|without) (on )?(fire|smoke|flames?)|false alarm|detector (battery|chirp\w*)|flame ?graph\w*)\b"
)

SAFETY_RULES: tuple[Rule, ...] = (
    R("fire", r"\b(on fire|c(au|ou)ght (on )?fire|catch(es|ing)? fire|set (on )?fire|burst into flames|in flames|flames?|fire (broke|started|spread|came))\b"),
    R("smoke or burning", r"\b(smoke|smoking|smouldering|smoldering|burning smell|burnt smell|smells? (of )?(burning|burnt|smoke|melting|plastic|electrical|rubber)|smelled of burning|something (is )?burning|started burning|scorch\w*|charred|melt(ed|ing))\b"),
    R("sparks or shock", r"\b(sparks?|sparking|arcing|electric(al)? shock|electrocut\w*|got shocked|shocked me|received a shock|got a shock)\b"),
    R("battery failure", r"\b(batter(y|ies))\b.{0,60}\b(swollen|swelling|bulging|bloated|explod\w*|leaking|burst|ruptured)\b|\b(swollen|bulging|bloated)\b.{0,30}\bbatter(y|ies)\b"),
    R("explosion", r"\b(explosion|explod\w*|loud bang|popped|burst)\b.{0,50}\b(monitor|laptop|pc|computer|battery|charger|ups|screen|psu|power supply|adapter)\b|\b(monitor|laptop|pc|computer|battery|charger|ups|screen|psu|power supply|adapter)\b.{0,50}\b(exploded|explod\w*|loud bang|made a bang|popped)\b"),
    R("water near equipment", r"\b(dripping|pouring|flooding|flooded|leaking|leak|burst pipe|water ingress)\b", r"\b(server|rack|comms room|data ?cent\w*|ups|switch(es)?|network cabinet|cabinet|wiring closet)\b"),
    R("overheating hazard", r"\b(overheat\w*|too hot to touch|burning hot|very hot)\b", r"\b(smell\w*|smoke|melt\w*|charger|batter(y|ies)|ups|power supply|psu|plug)\b"),
)
