from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from physician_network_discovery.models import ExtractedSignals, PageContent, UNKNOWN, NO, YES


EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(?:\+1[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}")
CONTACT_FORM_RE = re.compile(r"\b(contact us|contact form|request consultation|book consultation|schedule)\b", re.IGNORECASE)
CITY_STATE_RE = re.compile(r"\b([A-Z][a-zA-Z .'-]+),\s*(CA|California|TX|Texas|TN|Tennessee)\b")
STAFF_SIZE_RE = re.compile(r"\b(\d+\+?\s*(?:providers|physicians|doctors|nurse practitioners|locations|clinics|staff))\b", re.IGNORECASE)

STATE_ALIASES = {
    "ca": "California",
    "california": "California",
    "tx": "Texas",
    "texas": "Texas",
    "tn": "Tennessee",
    "tennessee": "Tennessee",
}

CLINIC_TYPE_RULES = [
    ("med_spa", ("med spa", "medical spa", "aesthetics", "aesthetic clinic")),
    ("wellness_clinic", ("wellness clinic", "wellness center", "wellness medicine")),
    ("longevity_clinic", ("longevity", "healthspan")),
    ("trt_clinic", ("trt", "testosterone replacement", "men's health")),
    ("weight_loss_clinic", ("weight loss", "medical weight loss", "semaglutide", "tirzepatide", "glp-1")),
    ("functional_medicine", ("functional medicine",)),
    ("concierge_medicine", ("concierge medicine",)),
    ("anti_aging", ("anti-aging", "anti aging")),
    ("regenerative_medicine", ("regenerative medicine", "regenerative")),
    ("hormone_clinic", ("hormone clinic", "hormone replacement", "hormone optimization", "hrt")),
    ("iv_therapy", ("iv therapy", "iv hydration", "vitamin infusion")),
    ("telehealth", ("telehealth", "virtual visit")),
    ("primary_care", ("direct primary care", "primary care")),
]

SERVICE_RULES = {
    "GLP1_program": ("semaglutide", "tirzepatide", "glp-1", "glp1", "weight loss injections"),
    "weight_loss_program": ("medical weight loss", "weight loss", "weight management", "weight loss injections"),
    "TRT_program": ("trt", "testosterone replacement", "men's health", "low t"),
    "HRT_program": ("hormone optimization", "hormone replacement", "hrt", "bioidentical", "women's hormone health"),
    "peptide_program": ("peptide therapy", "peptides"),
    "IV_therapy_program": ("iv therapy", "iv hydration", "vitamin infusion"),
    "telehealth": ("telehealth", "virtual visit", "online visit"),
}


class _HTMLTextExtractor(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.title_parts: list[str] = []
        self.meta_description = UNKNOWN
        self.text_parts: list[str] = []
        self.links: list[str] = []
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta" and attrs_dict.get("name", "").lower() == "description":
            self.meta_description = attrs_dict.get("content", "").strip() or UNKNOWN
        if tag == "a" and attrs_dict.get("href"):
            self.links.append(urljoin(self.base_url, attrs_dict["href"]))

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if not text or self._skip_depth:
            return
        if self._in_title:
            self.title_parts.append(text)
        self.text_parts.append(text)


def parse_html(url: str, html: str) -> PageContent:
    parser = _HTMLTextExtractor(url)
    parser.feed(html)
    title = " ".join(parser.title_parts).strip() or UNKNOWN
    text = " ".join(parser.text_parts).strip() or UNKNOWN
    links = list(dict.fromkeys(parser.links))
    return PageContent(
        url=url,
        title=title,
        meta_description=parser.meta_description,
        text=text,
        links=links,
        source_urls=[url],
    )


def detect_contact(text: str, links: list[str] | None = None, website_url: str = "") -> tuple[str, str, str]:
    phone_match = PHONE_RE.search(text)
    email_candidates = EMAIL_RE.findall(text)
    phone = phone_match.group(0) if phone_match else UNKNOWN
    contact_page = UNKNOWN
    for link in links or []:
        lowered = link.lower()
        if lowered.startswith("mailto:"):
            email_candidates.append(link[7:].split("?")[0])
        if "contact" in lowered or "appointment" in lowered or "consult" in lowered:
            contact_page = link
    public_email = choose_best_public_email(email_candidates, website_url)
    if contact_page == UNKNOWN and CONTACT_FORM_RE.search(text):
        contact_page = "present_on_page"
    return phone, public_email, contact_page


def choose_best_public_email(candidates: list[str], website_url: str) -> str:
    website_domain = urlparse(website_url).netloc.lower().removeprefix("www.")
    free_domains = {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com"}
    blocked_fragments = ("example.", "sentry", "wixpress", "wordpress", "cloudflare")
    ranked: list[tuple[int, str]] = []
    for candidate in dict.fromkeys(value.strip().lower() for value in candidates if value.strip()):
        if not EMAIL_RE.fullmatch(candidate) or any(fragment in candidate for fragment in blocked_fragments):
            continue
        local_part, email_domain = candidate.rsplit("@", 1)
        score = 0
        if email_domain == website_domain:
            score += 100
        elif email_domain in free_domains:
            score += 50
        if local_part in {"info", "hello", "sales", "office", "admin", "contact", "support", "wholesale", "partnerships"}:
            score += 20
        ranked.append((score, candidate))
    return max(ranked, default=(0, UNKNOWN))[1]


def detect_state_city(text: str, category: str = "") -> tuple[str, str]:
    match = CITY_STATE_RE.search(text)
    if match:
        city_words = match.group(1).strip().split()
        city = " ".join(city_words[-3:] if len(city_words) <= 3 else city_words[-1:])
        return STATE_ALIASES[match.group(2).lower()], city
    lowered_category = category.lower()
    for alias, state in STATE_ALIASES.items():
        if alias in lowered_category.split("_") or alias in lowered_category:
            return state, UNKNOWN
    lowered = text.lower()
    for alias, state in STATE_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            return state, UNKNOWN
    return UNKNOWN, UNKNOWN


def detect_clinic_type(text: str, category: str = "") -> str:
    combined = f"{category} {text}".lower()
    for clinic_type, keywords in CLINIC_TYPE_RULES:
        if any(keyword in combined for keyword in keywords):
            return clinic_type
    return "other"


def detect_programs(text: str) -> dict[str, str]:
    lowered = text.lower()
    return {
        field: YES if any(keyword in lowered for keyword in keywords) else NO
        for field, keywords in SERVICE_RULES.items()
    }


def detect_multiple_locations(text: str) -> str:
    lowered = text.lower()
    if re.search(r"\b(multiple locations|our locations|locations in|visit our clinics|\d+\+?\s+locations)\b", lowered):
        return YES
    if "location" in lowered:
        return UNKNOWN
    return NO


def detect_estimated_size(text: str) -> str:
    match = STAFF_SIZE_RE.search(text)
    return match.group(1) if match else UNKNOWN


def detect_active_marketing_presence(text: str, links: list[str] | None = None) -> str:
    combined = f"{text} {' '.join(links or [])}".lower()
    if any(term in combined for term in ("instagram.com", "facebook.com", "tiktok.com", "youtube.com", "/blog", "special offer", "membership")):
        return YES
    return NO


def detect_people(text: str) -> tuple[str, str]:
    owner_match = re.search(r"\b(?:owner|founder)\s*:?\s*(Dr\.\s*)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})", text)
    director_match = re.search(
        r"\b(?:medical director|chief medical officer)\s*:?\s*(Dr\.\s*)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})",
        text,
    )
    owner = owner_match.group(0).split(":", 1)[-1].strip() if owner_match else UNKNOWN
    director = director_match.group(0).split(":", 1)[-1].strip() if director_match else UNKNOWN
    return owner, director


def extract_services(text: str) -> str:
    signals = []
    lowered = text.lower()
    for service in (
        "Semaglutide",
        "Tirzepatide",
        "GLP-1",
        "Weight loss injections",
        "Hormone optimization",
        "Testosterone replacement",
        "TRT",
        "Men's health",
        "Women's hormone health",
        "Longevity",
        "Functional medicine",
        "Peptide therapy",
        "IV therapy",
        "Wellness memberships",
    ):
        if service.lower() in lowered:
            signals.append(service)
    return "; ".join(dict.fromkeys(signals)) if signals else UNKNOWN


def extract_signals(page: PageContent, category: str = "") -> ExtractedSignals:
    text = " ".join([page.title, page.meta_description, page.text])
    phone, public_email, contact_page = detect_contact(text, page.links, page.url)
    owner_name, medical_director_name = detect_people(text)
    state, city = detect_state_city(text, category)
    programs = detect_programs(text)
    return ExtractedSignals(
        clinic_type=detect_clinic_type(text, category),
        state=state,
        city=city,
        phone=phone,
        public_email=public_email,
        contact_page=contact_page,
        owner_name=owner_name,
        medical_director_name=medical_director_name,
        services_offered=extract_services(text),
        weight_loss_program=programs["weight_loss_program"],
        TRT_program=programs["TRT_program"],
        peptide_program=programs["peptide_program"],
        GLP1_program=programs["GLP1_program"],
        HRT_program=programs["HRT_program"],
        IV_therapy_program=programs["IV_therapy_program"],
        telehealth=programs["telehealth"],
        multiple_locations=detect_multiple_locations(text),
        estimated_size=detect_estimated_size(text),
        active_marketing_presence=detect_active_marketing_presence(text, page.links),
        source_urls=page.source_urls or [page.url],
    )
