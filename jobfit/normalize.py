"""Canonicalisation of skills and job titles.

The raw data is noisy: the same skill appears as "Communication", "communication skills",
"Excellent communication skills"; titles come from LinkedIn URLs with the company baked in
("housekeeper-i-pt-at-jacksonville-state-university-3802280436"). Every function here is
pure and deterministic so that the offline builder and the online engine agree exactly.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Optional
from urllib.parse import unquote

from . import taxonomy as T

# ======================================================================================
# Skills
# ======================================================================================
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"})
_LEADING_QUALIFIERS = re.compile(
    r"^(?:strong|excellent|good|great|solid|basic|advanced|proven|demonstrated|effective|exceptional|outstanding|"
    r"superior|working|in depth|deep|extensive|thorough|sound|familiarity with|familiar with|knowledge of|"
    r"knowledge in|proficiency in|proficiency with|proficient in|proficient with|experience with|experience in|"
    r"experience using|understanding of|expertise in|skilled in|skills in|ability to use|competency in|"
    r"strong knowledge of|working knowledge of|excellent written and verbal|highly)\s+"
)
_TRAILING_SUFFIX = re.compile(r"\s+(?:skills?|abilities|ability|proficiency|competency|competencies|expertise)$")
_PAREN = re.compile(r"\s*\(([^)]*)\)\s*")
_KEEP_CHARS = re.compile(r"[^a-z0-9+#./&' ]+")
_SPACES = re.compile(r"\s+")
# The source data stripped hyphens ("problem-solving" -> "problemsolving"); put the space back.
_COMPOUND = re.compile(
    r"\b(self|cross|multi|detail|fast|short|long|work|problem|decision|customer|results|goal|client|data|hands|"
    r"well|high|full|real|cost|time|user|in|on|quick|forward|safety|quality|process|team|people|solution|"
    r"service|mission|deadline|tech|computer|bi|tri)(?=(oriented|motivated|motivation|starter|functional|training|"
    r"tasking|paced|term|life|solving|making|facing|driven|focused|being|volume|stack|world|effective|sensitive|"
    r"house|site|call|thinking|learner|conscious|savvy|literate|lingual|management|directed|critical)\b)"
)


def _clean_text(s: str) -> str:
    s = s.translate(_QUOTES).lower().strip()
    s = s.replace("-", " ").replace("_", " ")
    s = _KEEP_CHARS.sub(" ", s)
    s = _SPACES.sub(" ", s).strip(" .,'&/")
    return s


@lru_cache(maxsize=400_000)
def skill_key(raw: str) -> str:
    """Return the canonical key for a raw skill string ('' if it is junk)."""
    if not raw:
        return ""
    s = str(raw).translate(_QUOTES).lower()
    # "Applied Behavior Analysis (ABA)" -> "applied behavior analysis" (alias mining happens in the builder)
    # but keep "401(k)" intact
    s = s.replace("401(k)", "401k").replace("403(b)", "403b")
    s = _PAREN.sub(" ", s)
    s = _clean_text(s)
    if not s:
        return ""
    s = _COMPOUND.sub(r"\1 ", s)
    for _ in range(3):
        s2 = _LEADING_QUALIFIERS.sub("", s)
        s2 = _TRAILING_SUFFIX.sub("", s2).strip()
        if s2 == s:
            break
        s = s2
    s = s.strip(" .'&/")
    s = T.SKILL_ALIASES.get(s, s)
    if len(s) < 1 or len(s) > 70 or s.isdigit():
        return ""
    return s


def paren_alias(raw: str) -> Optional[tuple[str, str]]:
    """'Applied Behavior Analysis (ABA)' -> ('aba', 'applied behavior analysis') when it looks like an acronym."""
    m = re.search(r"\(([^)]{2,8})\)", str(raw))
    if not m:
        return None
    abbr = _clean_text(m.group(1))
    if not abbr or " " in abbr or not abbr.isalnum() or abbr.isdigit():
        return None
    full = skill_key(raw)
    if not full or full == abbr:
        return None
    initials = "".join(w[0] for w in full.split() if w not in T.SMALL_WORDS)
    if initials.startswith(abbr[0]):
        return abbr, full
    return None


_BENEFIT_RX = re.compile("|".join(T.BENEFIT_PATTERNS))
_EDU_RX = re.compile("|".join(T.EDUCATION_PATTERNS))
_CRED_RX = re.compile("|".join(T.CREDENTIAL_PATTERNS))
_REQ_RX = re.compile("|".join(T.REQUIREMENT_PATTERNS))
_EXP_RX = re.compile(T.EXPERIENCE_PATTERN)
_EDU_LEVEL_RX = [(lvl, re.compile(rx)) for lvl, rx in T.EDUCATION_LEVELS]


@lru_cache(maxsize=200_000)
def skill_type(key: str) -> str:
    if not key:
        return "hard"
    if _BENEFIT_RX.search(key):
        return "benefit"
    if _EXP_RX.search(key) and ("year" in key or "yr" in key):
        return "experience"
    if _EDU_RX.search(key) and not _CRED_RX.search(key.replace("degree", "")):
        return "education"
    if key in T.SOFT_SKILLS:
        return "soft"
    if _CRED_RX.search(key):
        return "credential"
    if _REQ_RX.search(key):
        return "requirement"
    return "hard"


def education_level(key: str) -> int:
    for lvl, rx in _EDU_LEVEL_RX:
        if rx.search(key):
            return lvl
    return 0


def experience_years(key: str) -> Optional[int]:
    m = _EXP_RX.search(key)
    if not m:
        return None
    y = int(m.group(1))
    return y if 0 < y <= 30 else None


_CATEGORY_RX = [
    (name, re.compile(r"(?<![a-z0-9])(?:" + "|".join(re.escape(k) for k in sorted(kws, key=len, reverse=True)) + r")(?![a-z0-9])"))
    for name, kws in T.CATEGORIES
]


@lru_cache(maxsize=200_000)
def skill_category(key: str, stype: Optional[str] = None) -> str:
    stype = stype or skill_type(key)
    if stype == "soft":
        return "Soft Skills"
    if stype in ("benefit", "education", "experience", "requirement"):
        return {"benefit": "Benefits", "education": "Education", "experience": "Experience",
                "requirement": "Working Conditions"}[stype]
    for name, rx in _CATEGORY_RX:
        if rx.search(key):
            return name
    return "Credentials" if stype == "credential" else "Other"


def _smart_case(word: str) -> str:
    if word in T.ACRONYMS:
        return word.upper()
    if word in T.SMALL_WORDS:
        return word
    return word[:1].upper() + word[1:]


def prettify(key: str) -> str:
    """Display form for a key when no better raw spelling is known."""
    words = key.split(" ")
    out = [_smart_case(w) if i else (_smart_case(w) if w not in T.SMALL_WORDS else w.capitalize())
           for i, w in enumerate(words)]
    return " ".join(out)


# ======================================================================================
# Titles
# ======================================================================================
_JOB_ID = re.compile(r"-?\d{6,}$")
_NOISE_RX = re.compile(
    r"(?<![a-z0-9])(?:" + "|".join(re.escape(p) for p in sorted(T.TITLE_NOISE_PHRASES, key=len, reverse=True)) + r")(?![a-z0-9])"
)
_TRAVEL_RX = re.compile(r"\btravel(?:ing|ling)?\b(?!\s+(?:agent|consultant|coordinator|advisor|manager|specialist|counselor))")
_TITLE_KEEP = re.compile(r"[^a-z0-9+#& ]+")
_GENDERED = {"hostess": "host", "waitress": "server", "waiter": "server", "waitstaff": "server",
             "salesman": "salesperson", "saleswoman": "salesperson", "foreman": "foreperson"}
_LEVEL_RULES = [
    ("Internship", re.compile(r"\b(intern|interns|internship|co op|coop|summer associate)\b")),
    ("Director+", re.compile(r"\b(director|vice president|head of|chief|president|cxo|ceo|cfo|cto|coo|cio|"
                             r"ciso|cmo|evp|svp|avp|vp)\b")),
    ("Manager", re.compile(r"\b(manager|supervisor|superintendent|foreperson)\b")),
    ("Lead", re.compile(r"\b(lead|principal|staff engineer|staff software|staff data|staff scientist|architect|"
                        r"distinguished|fellow)\b")),
    ("Senior", re.compile(r"\b(senior|sr|snr|iii|iv|experienced|expert)\b")),
    ("Entry", re.compile(r"\b(junior|jr|entry|trainee|apprentice|graduate|new grad|i|1|associate|"
                         r"helper|beginner)\b")),
]


def split_job_link(value: str) -> tuple[str, str]:
    """LinkedIn job URL -> (title text, company text). Plain titles are returned unchanged."""
    s = str(value or "").strip()
    if "/" not in s:
        return s, ""
    slug = s.split("?")[0].split("#")[0].rstrip("/").split("/")[-1]
    slug = unquote(slug)
    slug = _JOB_ID.sub("", slug)
    title, company = (slug.split("-at-", 1) + [""])[:2] if "-at-" in slug else (slug, "")
    return title.replace("-", " "), company.replace("-", " ")


def detect_level(text: str) -> str:
    t = " " + text.lower() + " "
    for name, rx in _LEVEL_RULES:
        if rx.search(t):
            return name
    return "Mid"


@lru_cache(maxsize=500_000)
def title_key(title: str) -> tuple[str, str]:
    """Raw title text -> (canonical role key, seniority level)."""
    s = str(title or "").translate(_QUOTES).lower()
    s = re.split(r"\s[-|/]\s|\s?[–—|(]", s)[0] if re.search(r"\s[-|]\s|[–—|(]", s) else s
    s = s.replace("&", " & ").replace("/", " ")
    s = _TITLE_KEEP.sub(" ", s)
    tokens = [t for t in s.split() if t]
    tokens = [T.TITLE_ABBREVIATIONS.get(t, t) for t in tokens]
    tokens = [_GENDERED.get(t, t) for t in tokens]
    s = " ".join(tokens)
    level = detect_level(s)
    s = _TRAVEL_RX.sub(" ", s)
    s = _NOISE_RX.sub(" ", s)
    s = re.sub(r"\b\d+[a-z]*\b", " ", s)  # numbers, "4131", "2nd"
    words = [w for w in s.split() if w not in T.SENIORITY_STRIP and (len(w) > 1 or w in {"&"})]
    # drop repeated words (e.g. "registered nurse rn" -> "registered nurse registered nurse")
    seen: set[str] = set()
    dedup = []
    for w in words:
        if w in seen and w not in T.SMALL_WORDS:
            continue
        seen.add(w)
        dedup.append(w)
    words = dedup
    # drop trailing acronym of preceding words: "licensed marriage and family therapist lmft"
    if len(words) >= 3:
        last = words[-1]
        content = [w for w in words[:-1] if w not in T.SMALL_WORDS]
        if 2 <= len(last) <= 6 and len(content) >= len(last):
            if "".join(w[0] for w in content[-len(last):]) == last:
                words = words[:-1]
    while words and words[0] in T.SMALL_WORDS:
        words.pop(0)
    while words and words[-1] in T.SMALL_WORDS:
        words.pop()
    return " ".join(words[:8]), level


def company_name(text: str) -> str:
    s = _SPACES.sub(" ", str(text or "")).strip()
    s = s.split(" at ")[0]  # "maxim healthcare services at health ecareers"
    if not s:
        return ""
    return " ".join(_smart_case(w) for w in s.lower().split())


def title_ngrams(key: str, max_n: int = 6) -> list[str]:
    """All contiguous word n-grams (longest first) used to map rare titles onto frequent roles."""
    words = key.split()
    out = []
    for n in range(min(max_n, len(words)), 0, -1):
        for i in range(len(words) - n + 1):
            out.append(" ".join(words[i:i + n]))
    return out


def is_job_board(name: str) -> bool:
    n = " ".join(str(name).lower().replace(".", " ").split())
    return n in T.JOB_BOARDS or n.startswith("jobs via ")


def employer_concentration(top_companies: list, n_postings: int) -> float:
    """Share of a role's postings from its largest real employer (job boards excluded)."""
    board = sum(c for name, c in top_companies if is_job_board(name))
    real = [c for name, c in top_companies if not is_job_board(name)]
    denom = max(1, n_postings - board)
    return (real[0] / denom) if real else 0.0
