"""Kontrole ISO/IEC 27001:2022, załącznik A (93 kontrole w 4 grupach). Czysty moduł: lista i walidacja.

Tytuły w brzmieniu angielskim normy – plan wskazuje kontrolę jej numerem (np. "A.8.13").
"""
from typing import NamedTuple


class Control(NamedTuple):
    code: str
    title: str
    theme: str


THEMES = {
    "5": "Organizational",
    "6": "People",
    "7": "Physical",
    "8": "Technological",
}

_TITLES: dict[str, list[str]] = {
    "5": [
        "Policies for information security",
        "Information security roles and responsibilities",
        "Segregation of duties",
        "Management responsibilities",
        "Contact with authorities",
        "Contact with special interest groups",
        "Threat intelligence",
        "Information security in project management",
        "Inventory of information and other associated assets",
        "Acceptable use of information and other associated assets",
        "Return of assets",
        "Classification of information",
        "Labelling of information",
        "Information transfer",
        "Access control",
        "Identity management",
        "Authentication information",
        "Access rights",
        "Information security in supplier relationships",
        "Addressing information security within supplier agreements",
        "Managing information security in the ICT supply chain",
        "Monitoring, review and change management of supplier services",
        "Information security for use of cloud services",
        "Information security incident management planning and preparation",
        "Assessment and decision on information security events",
        "Response to information security incidents",
        "Learning from information security incidents",
        "Collection of evidence",
        "Information security during disruption",
        "ICT readiness for business continuity",
        "Legal, statutory, regulatory and contractual requirements",
        "Intellectual property rights",
        "Protection of records",
        "Privacy and protection of PII",
        "Independent review of information security",
        "Compliance with policies, rules and standards for information security",
        "Documented operating procedures",
    ],
    "6": [
        "Screening",
        "Terms and conditions of employment",
        "Information security awareness, education and training",
        "Disciplinary process",
        "Responsibilities after termination or change of employment",
        "Confidentiality or non-disclosure agreements",
        "Remote working",
        "Information security event reporting",
    ],
    "7": [
        "Physical security perimeters",
        "Physical entry",
        "Securing offices, rooms and facilities",
        "Physical security monitoring",
        "Protecting against physical and environmental threats",
        "Working in secure areas",
        "Clear desk and clear screen",
        "Equipment siting and protection",
        "Security of assets off-premises",
        "Storage media",
        "Supporting utilities",
        "Cabling security",
        "Equipment maintenance",
        "Secure disposal or re-use of equipment",
    ],
    "8": [
        "User endpoint devices",
        "Privileged access rights",
        "Information access restriction",
        "Access to source code",
        "Secure authentication",
        "Capacity management",
        "Protection against malware",
        "Management of technical vulnerabilities",
        "Configuration management",
        "Information deletion",
        "Data masking",
        "Data leakage prevention",
        "Information backup",
        "Redundancy of information processing facilities",
        "Logging",
        "Monitoring activities",
        "Clock synchronization",
        "Use of privileged utility programs",
        "Installation of software on operational systems",
        "Networks security",
        "Security of network services",
        "Segregation of networks",
        "Web filtering",
        "Use of cryptography",
        "Secure development life cycle",
        "Application security requirements",
        "Secure system architecture and engineering principles",
        "Secure coding",
        "Security testing in development and acceptance",
        "Outsourced development",
        "Separation of development, test and production environments",
        "Change management",
        "Test information",
        "Protection of information systems during audit testing",
    ],
}

CONTROLS: tuple[Control, ...] = tuple(
    Control(f"A.{group}.{number}", title, THEMES[group])
    for group, titles in _TITLES.items()
    for number, title in enumerate(titles, start=1)
)
_BY_CODE = {c.code: c for c in CONTROLS}


def normalize(code: str) -> str:
    """„a.8.13 ” → „A.8.13”; dopuszcza też zapis bez prefiksu („8.13”)."""
    code = code.strip().upper()
    return code if code.startswith("A.") else f"A.{code}"


def get(code: str) -> Control | None:
    return _BY_CODE.get(normalize(code))


def is_valid(code: str) -> bool:
    return get(code) is not None
