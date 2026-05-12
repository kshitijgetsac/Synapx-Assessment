from __future__ import annotations

import re


LEGAL_NOTICE_START = re.compile(r"\bApplicable in Alabama\b", re.IGNORECASE)


def clean_claim_text(text: str) -> str:
    """Remove repeated whitespace and boilerplate that can confuse routing."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _remove_acord_legal_notices(text)
    text = _remove_form_footers(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _remove_acord_legal_notices(text: str) -> str:
    match = LEGAL_NOTICE_START.search(text)
    if match:
        text = text[: match.start()]
    return text


def _remove_form_footers(text: str) -> str:
    dropped = []
    for line in text.splitlines():
        if re.search(r"Forms Boss|Impressive Publishing|ACORD CORPORATION|Page \d+ of \d+", line):
            continue
        dropped.append(line)
    return "\n".join(dropped)
