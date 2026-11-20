"""Find skills, education and experience in free text (resumes, job descriptions).

Matching is dictionary based against the index vocabulary: greedy longest-phrase matching
over normalised tokens, with guards against common false positives (ambiguous English words
such as "Excel"/"excel at", one/two-letter acronyms, and generic words like "management").
Every hit carries a snippet so the user can verify why it was detected.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from . import normalize as N
from .normalize import title_key

MAX_N = 6

# require a capitalised mention ("Excel", "React") - the lowercase form is usually an English word
AMBIGUOUS = {
    "excel", "microsoft excel", "word", "microsoft word", "access", "microsoft access", "swift", "rust", "spring",
    "ruby", "dart", "less", "sketch", "chef", "puppet", "salt", "julia", "pig", "hive", "shell", "lean", "oracle",
    "office", "teams", "slack", "zoom", "outlook", "microsoft outlook", "windows", "unity", "maven", "jenkins",
    "flask", "sage", "drive", "box", "square", "notion", "basic", "pascal", "processing", "elm", "crystal", "spark",
    "storm", "presto", "airflow", "mode", "ember", "meteor", "express.js", "nest", "next.js", "react", "angular",
    "redux", "jest", "mocha", "cypress", "go", "r", "c", "visual", "epic", "workday", "looker", "keystone", "ansible",
    "terraform", "kafka", "mercury", "atlas", "bamboo", "confluence", "jira", "asana", "trello", "monday", "canvas",
    "blackboard", "illustrator", "premiere", "acrobat", "lightroom", "after effects", "aurora", "dynamo", "cassandra",
    "prism", "ionic", "vision",
}
# never extracted from free text - too generic to be meaningful on their own
EXCLUDE = {
    "management", "development", "design", "support", "service", "operations", "engineering", "research", "training",
    "planning", "reporting", "safety", "testing", "english", "writing", "editing", "building", "cleaning", "driving",
    "analysis", "technology", "science", "learning", "administration", "business", "software", "quality",
    "assessment", "evaluation", "implementation", "installation", "inspection", "coordination", "procedures",
    "specifications", "email", "hiring", "accuracy", "computer", "math", "health", "care", "customer", "data",
    "project", "team", "work", "experience", "detail", "organization", "travel", "documentation", "presentation",
    "monitoring", "security", "maintenance", "production", "manufacturing", "marketing", "finance", "legal",
    "education", "teaching", "consulting", "strategy", "communication", "leadership", "sales", "compliance",
    "scheduling", "budgeting", "records", "policy", "policies", "insurance", "investigation", "inventory",
    "accounting", "nursing", "construction", "logistics", "purchasing", "recruiting", "networking", "mentoring",
    "coaching", "negotiation", "troubleshooting", "analytical", "organizational", "interpersonal", "independence",
    "integrity", "patience", "motivation", "initiative", "flexibility", "reliability", "creativity", "innovation",
    "collaboration", "teamwork", "multitasking", "accountability", "professionalism", "empathy", "time", "reading",
    "speaking", "listening", "it", "hr", "pr", "us",
}
# generic words above that ARE worth extracting when written as an explicit skill-list item
EXPLICIT_OK = {
    "communication", "leadership", "sales", "marketing", "accounting", "nursing", "teaching", "negotiation",
    "troubleshooting", "mentoring", "coaching", "budgeting", "scheduling", "teamwork", "collaboration",
    "multitasking", "creativity", "compliance", "recruiting", "consulting", "logistics", "purchasing", "inventory",
    "documentation", "presentation", "maintenance", "construction", "networking", "security", "ai", "ml", "qa",
    "ui", "ux", "c", "go", "it", "hr", "pr", "project management", "data analysis", "strategy", "research", "design",
    "analytical", "organizational", "interpersonal", "time management", "finance", "legal", "education",
}

_TOKEN = re.compile(r"\.?[A-Za-z0-9][A-Za-z0-9+#.&'/]*")
_TRIM = ".,'/&"

_PREFERRED_HDR = re.compile(r"\b(preferred|nice to have|nice-to-have|bonus|a plus|desired|desirable|good to have|"
                            r"pluses|optional)\b", re.I)
_REQUIRED_HDR = re.compile(r"\b(requirements?|required|qualifications|must have|must-have|you have|you bring|"
                           r"what you.ll need|minimum|basic qualifications|responsibilities|what you.ll do|skills)\b", re.I)


# Boilerplate words of job ads and resumes that appear as "skills" in a few noisy postings.
STOP = {
    "excellent", "strong", "good", "great", "ability", "abilities", "able", "skills", "skill", "requirements",
    "requirement", "responsibilities", "responsibility", "qualifications", "qualification", "duties", "role",
    "position", "job", "company", "candidate", "candidates", "applicant", "about", "summary", "objective",
    "profile", "overview", "description", "benefits", "salary", "compensation", "nice", "plus", "bonus",
    "preferred", "required", "desired", "optional", "minimum", "years", "year", "month", "months", "degree",
    "related field", "years of experience", "experience in", "turn", "write", "build", "maintain", "partner",
    "partners", "partnership", "decisions", "decision", "findings", "insights", "insight", "product", "products",
    "stakeholders", "stakeholder", "tests", "test", "concepts", "concept", "tools", "tool", "technologies",
    "technology", "systems", "system", "solutions", "solution", "process", "processes", "results", "result",
    "impact", "growth", "success", "value", "values", "mission", "vision", "culture", "environment", "people",
    "customers", "clients", "client", "users", "user", "business", "work", "working", "workplace", "office",
    "projects", "project", "tasks", "task", "goals", "goal", "plans", "plan", "ideas", "idea", "quality",
    "support", "service", "services", "help", "drive", "own", "lead", "manage", "develop", "create", "design",
    "deliver", "improve", "ensure", "provide", "perform", "use", "using", "including", "knowledge",
    "understanding", "familiarity", "proficiency", "expertise", "background", "track record", "opportunity",
    "opportunities", "team", "teams", "members", "member", "staff", "department", "organization", "level",
    "high", "new", "key", "core", "data", "information", "analysis", "reports", "report", "tools and technologies",
    "technical skills", "soft skills", "hard skills", "computer skills", "other duties", "as assigned",
    "full time", "part time", "remote", "hybrid", "onsite", "travel", "english", "spanish", "us", "usa",
    "sales data", "customer insights", "economics", "computer science", "engineering", "statistics degree",
    "mathematics", "physics", "finance degree", "accounting degree", "relevant field", "equivalent experience",
    "presentations", "meetings", "documents", "requests", "issues", "problems", "changes",
    "operations", "activities", "standards", "policies", "procedures", "guidelines", "requirements gathering",
    # job-title words and resume furniture
    "analyst", "engineer", "manager", "developer", "specialist", "consultant", "technician", "associate",
    "assistant", "coordinator", "director", "representative", "administrator", "officer", "supervisor", "senior",
    "junior", "intern", "internship", "field", "technical", "state", "university", "college", "school",
    "institute", "academy", "present", "current", "customer insight", "references", "available upon request",
}
_SKILL_SECTION = re.compile(r"\b(skills?|competenc|technolog|tools|expertise|tech stack|proficienc|languages)", re.I)


@dataclass
class Hit:
    sid: int
    count: int = 0
    first_pos: int = 0
    snippet: str = ""
    preferred_only: bool = True
    explicit: bool = False
    forms: set = field(default_factory=set)


class Extractor:
    """Dictionary matcher with evidence rules tuned for precision (a wrong skill erodes trust more
    than a missed one - the user can always add skills by hand)."""

    def __init__(self, keys: list[str], types: list[str], df, aliases: dict[str, str], min_df: int = 15,
                 single_min_df: Optional[int] = None, role_keys: Optional[set] = None,
                 curated_aliases: Optional[set] = None):
        self.keys = keys
        self.df = df
        self.single_min_df = single_min_df if single_min_df is not None else min_df
        role_keys = role_keys or set()
        key2id = {k: i for i, k in enumerate(keys)}
        self.lex: dict[str, int] = {}
        self.weak: set[str] = set()      # entries that need typographic or list evidence
        self.upper_only: set[str] = set()  # mined acronyms: must be written in capitals
        self.title_like: set[str] = set()  # job titles: only count inside explicit skill lists
        for i, k in enumerate(keys):
            if types[i] not in ("hard", "soft", "credential") or df[i] < min_df or not k:
                continue
            if k in STOP:
                continue
            # junk combos such as "communication and problemsolving" -> match the parts instead
            for sep in (" and ", " or "):
                if sep in k:
                    left, right = k.split(sep, 1)
                    lo, ro = key2id.get(left), key2id.get(right)
                    if lo is not None and ro is not None and df[i] * 20 < min(df[lo], df[ro]):
                        break
            else:
                self.lex[k] = i
                if k in role_keys or (" " in k and title_key(k)[0] in role_keys):
                    self.title_like.add(k)
                elif " " not in k and df[i] < self.single_min_df:
                    self.weak.add(k)
        known = set(self.lex.values())
        curated_aliases = curated_aliases if curated_aliases is not None else set(aliases)
        for a, full in aliases.items():
            sid = key2id.get(full)
            if sid is None or sid not in known or a in self.lex or len(a) < 2 or a in STOP:
                continue
            self.lex[a] = sid
            if a not in curated_aliases and len(a) <= 4:
                self.upper_only.add(a)

    # ------------------------------------------------------------------ tokenisation
    def _tokens(self, text: str):
        toks = []
        for m in _TOKEN.finditer(text):
            raw = m.group(0)
            low = raw.lower().rstrip(_TRIM)
            if not low:
                continue
            if ("/" in low or (("." in low) and not low.startswith("."))) and low not in self.lex:
                # split compounds such as "Python/SQL" or "skills.Python" unless they are a known phrase
                start = m.start()
                for part in re.finditer(r"[A-Za-z0-9+#&']+", raw):
                    p = part.group(0)
                    toks.append((p.lower().rstrip(_TRIM), p, start + part.start()))
                continue
            toks.append((low, raw.rstrip(_TRIM), m.start()))
        return toks

    @staticmethod
    def _typographic(original: str, line: str, pos: int) -> bool:
        """Written like a proper noun / technical term rather than an ordinary word."""
        if any(not c.isalpha() for c in original):  # C++, .NET, Node.js, S3
            return True
        if len(original) >= 2 and original.isupper():  # SQL, AWS
            return True
        if any(c.isupper() for c in original[1:]):  # BigQuery, PostgreSQL
            return True
        if original[:1].isupper():  # capitalised, but not just because it starts a sentence / bullet
            before = line[:pos].rstrip()
            return bool(before) and before[-1] not in ".!?:;-•*\u2022(" and not before.endswith("  ")
        return False

    def _ok_case(self, key: str, originals: list[str], next_low: Optional[str]) -> bool:
        first = originals[0]
        if key in self.upper_only:
            return first.isupper()
        if len(key) <= 2:
            if key == "go":
                return first in ("Go", "GO") and next_low not in ("to", "getter", "live", "lang")
            return first.isupper() or first in ("C++", "C#")
        if key in AMBIGUOUS:
            return first[:1].isupper()
        return True

    # ------------------------------------------------------------------ public
    def extract(self, text: str, mode: str = "resume") -> list[Hit]:
        """mode: 'resume' or 'jd' (jd tracks required vs preferred sections)."""
        if not text:
            return []
        text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2019", "'")
        hits: dict[int, Hit] = {}
        offset = 0
        section_pref = False
        skills_section = False
        for line in text.splitlines(keepends=True):
            stripped = line.strip()
            bullet = bool(re.match(r"[-*•▪●]\s", stripped))
            is_header = 0 < len(stripped) <= 60 and "," not in stripped and not bullet and (
                stripped.endswith(":") or stripped.isupper() or
                (len(stripped.split()) <= 4 and stripped[0].isupper() and not stripped.endswith(".")))
            line_pref = bool(_PREFERRED_HDR.search(stripped))
            line_req = bool(_REQUIRED_HDR.search(stripped))
            if is_header:
                skills_section = bool(_SKILL_SECTION.search(stripped))
            if is_header and mode == "jd":
                if line_pref:
                    section_pref = True
                elif line_req:
                    section_pref = False
            # section headings ("Nice to have:", "Requirements") are structure, not content
            if is_header and (line_pref or line_req) and "," not in stripped:
                offset += len(line)
                continue
            preferred = section_pref or (line_pref and not is_header)
            # explicit list context: comma/bullet separated short items, or a "Skills:" line
            n_items = len(re.split(r"\s*[,;|\u2022]\s*", stripped))
            explicit_line = (skills_section and not is_header) or \
                (n_items >= 3 and len(stripped) / n_items < 28) or \
                bool(re.match(r"(technical |core )?(skills|competencies|tools|technologies|tech stack)\s*[:\-]", stripped, re.I))
            # in a job ad, bullet points are requirement lists: generic skills ("communication") count there
            relax = explicit_line or (mode == "jd" and bool(re.match(r"[-*\u2022\u25aa\u25cf]\s", stripped)))
            self._scan_line(line, offset, hits, preferred, explicit_line, relax)
            offset += len(line)
        out = [h for h in hits.values()]
        for h in out:
            pos = max(0, h.first_pos - 70)
            snip = text[pos: h.first_pos + 90].replace("\n", " ").strip()
            h.snippet = ("..." if pos > 0 else "") + re.sub(r"\s+", " ", snip) + "..."
        out.sort(key=lambda h: (-h.count, h.first_pos))
        return out

    def _scan_line(self, line, offset, hits, preferred, explicit_line, relax):
        toks = self._tokens(line)
        i = 0
        while i < len(toks):
            matched = False
            for n in range(min(MAX_N, len(toks) - i), 0, -1):
                window = toks[i:i + n]
                phrase = " ".join(t[0] for t in window)
                sid = self.lex.get(phrase)
                key = phrase
                if sid is None and phrase.endswith("s") and len(phrase) > 3:
                    sid = self.lex.get(phrase[:-1])
                    key = phrase[:-1]
                if sid is None:
                    continue
                canon = self.keys[sid]
                if (canon in EXCLUDE or key in EXCLUDE) and not (relax and (canon in EXPLICIT_OK or key in EXPLICIT_OK)):
                    continue
                if key in self.title_like and not explicit_line:
                    continue
                if key in self.weak and not explicit_line and not self._typographic(window[0][1], line, window[0][2]):
                    continue
                nxt = toks[i + n][0] if i + n < len(toks) else None
                if not self._ok_case(key, [t[1] for t in window], nxt):
                    continue
                h = hits.get(sid)
                if h is None:
                    h = hits[sid] = Hit(sid=sid, first_pos=offset + window[0][2])
                h.count += 1
                h.forms.add(" ".join(t[1] for t in window))
                if not preferred:
                    h.preferred_only = False
                if explicit_line:
                    h.explicit = True
                i += n
                matched = True
                break
            if not matched:
                i += 1


# ======================================================================================
# Education & experience
# ======================================================================================
def _edu_rx(alts: str) -> re.Pattern:
    # letters must not touch the match on either side; works for abbreviations ending in "." too
    return re.compile(rf"(?<![a-z])(?:{alts})(?![a-z])", re.I)


_EDU_TEXT = [
    (5, _edu_rx(r"ph\.?\s?d\.?|doctorate|doctoral|doctor of|m\.d\.|pharm\.?d|j\.d\.|juris doctor|d\.d\.s\.?|psy\.?d|dnp|ed\.d\.?")),
    (4, _edu_rx(r"master'?s|masters|m\.s\.|m\.sc\.?|msc|m\.a\.|mba|m\.b\.a\.?|m\.eng\.?|meng|mph|msw|msn|m\.ed\.?|llm|graduate degree")),
    (3, _edu_rx(r"bachelor'?s|bachelors|b\.s\.|b\.sc\.?|bsc|b\.a\.|b\.eng\.?|beng|b\.tech|btech|bba|bsn|b\.com|undergraduate degree|4-year degree|four-year degree")),
    (2, _edu_rx(r"associate'?s degree|associate degree|associate of (?:arts|science|applied)|a\.a\.s?\.|2-year degree|two-year degree")),
    (1, _edu_rx(r"high school|ged|secondary school")),
]
_YEARS_STATED = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)(?:'s)?\s+(?:of\s+)?(?:\w+\s+){0,4}?(?:experience|exp\b)", re.I)
_YEARS_PLAIN = re.compile(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.I)
_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_RANGE = re.compile(
    rf"(?:{_MONTHS}\s*)?((?:19|20)\d{{2}})\s*(?:-|to|until|–|—)\s*(?:{_MONTHS}\s*)?((?:19|20)\d{{2}}|present|current|now|today|date)",
    re.I)


def detect_education(text: str) -> tuple[int, Optional[str]]:
    best, ev = 0, None
    for lvl, rx in _EDU_TEXT:
        m = rx.search(text or "")
        if m and lvl > best:
            best, ev = lvl, m.group(0)
            break  # list is ordered high -> low
    return best, ev


def detect_required_education(text: str) -> tuple[int, Optional[str]]:
    """For a JD: the *lowest* degree mentioned is usually the minimum requirement."""
    found = []
    for lvl, rx in _EDU_TEXT:
        m = rx.search(text or "")
        if m:
            found.append((lvl, m.group(0)))
    if not found:
        return 0, None
    lvl, ev = min(found)
    return lvl, ev


def detect_resume_years(text: str) -> dict:
    stated = [int(m.group(1)) for m in _YEARS_STATED.finditer(text or "") if 0 < int(m.group(1)) <= 45]
    this_year = date.today().year
    spans = []
    for m in _RANGE.finditer(text or ""):
        a = int(m.group(1))
        b_raw = m.group(2).lower()
        b = this_year if not b_raw[:1].isdigit() else int(b_raw)
        if 1970 <= a <= b <= this_year and b - a <= 45:
            spans.append((a, b))
    total = 0
    if spans:
        spans.sort()
        cur_a, cur_b = spans[0]
        for a, b in spans[1:]:
            if a <= cur_b + 1:  # overlapping or back-to-back roles (2016-2018, 2019-2021)
                cur_b = max(cur_b, b)
            else:
                total += cur_b - cur_a
                cur_a, cur_b = a, b
        total += cur_b - cur_a
    estimate = max(stated) if stated else (total if spans else None)
    return {"stated": max(stated) if stated else None, "from_dates": total if spans else None,
            "estimate": estimate, "n_date_ranges": len(spans)}


def detect_required_years(text: str) -> Optional[int]:
    vals = [int(m.group(1)) for m in _YEARS_STATED.finditer(text or "") if 0 < int(m.group(1)) <= 20]
    if not vals:
        vals = [int(m.group(1)) for m in _YEARS_PLAIN.finditer(text or "") if 0 < int(m.group(1)) <= 15]
    return min(vals) if vals else None
