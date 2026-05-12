from __future__ import annotations

import re

from app.schemas import ClaimFields


LABEL_STOPWORDS = {
    "agency",
    "carrier",
    "contact",
    "policy number",
    "date of birth",
    "primary phone",
    "primary e-mail address",
    "secondary e-mail address",
    "location of loss",
    "description of accident",
    "insured vehicle",
    "year",
    "make",
    "model",
    "plate number",
    "state",
    "v.i.n.",
    "estimate amount",
    "remarks",
    "page",
}


def fallback_extract_fields(text: str) -> ClaimFields:
    lines = _useful_lines(text)

    policy_number = _find_value(lines, ["policy number", "policy #"])
    policyholder = _find_value(lines, ["policyholder name", "name of insured", "insured name"])
    effective_dates = _regex_first(
        text,
        [
            r"(?:effective dates?|policy period)\s*[:\-]\s*([^\n]+)",
            r"\b(\d{1,2}/\d{1,2}/\d{2,4}\s*(?:to|-|through)\s*\d{1,2}/\d{1,2}/\d{2,4})\b",
        ],
    )

    incident_date = _find_value(lines, ["date of loss", "incident date", "loss date"])
    incident_time = _find_value(lines, ["time of loss", "incident time", "loss time"])
    if not incident_time:
        incident_time = _regex_first(text, [r"\b(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm)?)\b"])

    location = _find_value(lines, ["location of loss", "incident location", "loss location", "location"])
    description = _find_multiline_value(
        lines,
        ["description of accident", "accident description", "incident description", "description"],
    )

    claimant = _find_value(lines, ["claimant", "reported by", "name of insured", "insured name"])
    contact_details = _extract_contact_details(text)
    third_parties = _extract_list_value(lines, ["third parties", "third party", "other driver"])

    asset_type = _find_value(lines, ["asset type", "vehicle type", "body type"])
    if not asset_type and re.search(r"\bautomobile loss notice\b|\bvehicle\b", text, re.IGNORECASE):
        asset_type = "Automobile"

    asset_id = _find_value(lines, ["asset id", "vin", "v.i.n.", "plate number"])
    estimated_damage = _extract_money_near(
        text,
        ["estimated damage", "estimate amount", "damage estimate", "initial estimate"],
    )

    claim_type = _find_value(lines, ["claim type", "line of business", "type of claim"])
    if not claim_type:
        claim_type = _infer_claim_type(text)

    attachments = _extract_attachments(text)

    return ClaimFields.model_validate(
        {
            "policyInformation": {
                "policyNumber": policy_number,
                "policyholderName": policyholder,
                "effectiveDates": effective_dates,
            },
            "incidentInformation": {
                "date": incident_date,
                "time": incident_time,
                "location": location,
                "description": description,
            },
            "involvedParties": {
                "claimant": claimant,
                "thirdParties": third_parties,
                "contactDetails": contact_details,
            },
            "assetDetails": {
                "assetType": asset_type,
                "assetId": asset_id,
                "estimatedDamage": estimated_damage,
            },
            "claimType": claim_type,
            "attachments": attachments,
            "initialEstimate": estimated_damage,
        }
    )


def _useful_lines(text: str) -> list[str]:
    return [line.strip(" :\t") for line in text.splitlines() if line.strip(" :\t")]


def _find_value(lines: list[str], labels: list[str]) -> str | None:
    lowered_labels = [label.lower() for label in labels]
    for index, line in enumerate(lines):
        lower_line = _normalize_label(line)
        for label in lowered_labels:
            if lower_line == label:
                return _next_value(lines, index)
            match = re.match(rf"^{re.escape(label)}\b\s*[:#-]\s*(.+)$", line, re.IGNORECASE)
            if match and _looks_like_value(match.group(1)):
                return match.group(1).strip()
    return None


def _find_multiline_value(lines: list[str], labels: list[str], max_lines: int = 5) -> str | None:
    lowered_labels = [label.lower() for label in labels]
    for index, line in enumerate(lines):
        lower_line = _normalize_label(line)
        if any(lower_line.startswith(label) for label in lowered_labels):
            inline = re.split(r"\s[:\-]\s|[:\-]\s*", line, maxsplit=1)
            if len(inline) == 2 and _looks_like_value(inline[1]):
                return inline[1].strip()

            values: list[str] = []
            for candidate in lines[index + 1 : index + 1 + max_lines]:
                if _is_probable_label(candidate):
                    break
                values.append(candidate)
            if values:
                return " ".join(values)
    return None


def _next_value(lines: list[str], index: int) -> str | None:
    for candidate in lines[index + 1 : index + 4]:
        if _looks_like_value(candidate):
            return candidate.strip()
    return None


def _looks_like_value(value: str | None) -> bool:
    if not value:
        return False
    value = value.strip()
    if value.startswith("(") and value.endswith(")"):
        return False
    if re.search(r"\b(first|middle|last|if applicable|a/c|no|ext|same as|may be attached)\b", value, re.IGNORECASE):
        return False
    normalized = _normalize_label(value)
    if normalized in LABEL_STOPWORDS:
        return False
    if re.fullmatch(r"[A-Z /#().,-]{3,}", value) and len(value.split()) <= 5:
        return False
    return True


def _is_probable_label(value: str) -> bool:
    normalized = _normalize_label(value)
    if normalized in LABEL_STOPWORDS:
        return True
    if normalized.endswith(":"):
        return True
    return bool(re.fullmatch(r"[A-Z0-9 /#().,-]{3,}", value) and len(value.split()) <= 6)


def _normalize_label(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip(" :#").lower())


def _regex_first(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip(" .")
    return None


def _extract_money_near(text: str, labels: list[str]) -> float | None:
    for label in labels:
        pattern = rf"{re.escape(label)}\s*[:\-]?\s*\$?\s*([0-9][0-9,]*(?:\.\d+)?)"
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return _to_float(match.group(1))

    money_values = re.findall(r"\$\s*([0-9][0-9,]*(?:\.\d+)?)", text)
    if money_values:
        return _to_float(money_values[0])
    return None


def _to_float(value: str) -> float:
    return float(value.replace(",", ""))


def _extract_contact_details(text: str) -> str | None:
    phones = re.findall(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}", text)
    emails = re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    details = phones + emails
    return ", ".join(dict.fromkeys(details)) or None


def _extract_list_value(lines: list[str], labels: list[str]) -> list[str]:
    value = _find_value(lines, labels)
    if not value:
        return []
    return [item.strip() for item in re.split(r",|;", value) if item.strip()]


def _extract_attachments(text: str) -> list[str]:
    explicit = _regex_first(text, [r"attachments?\s*[:\-]\s*([^\n]+)"])
    if explicit:
        if explicit.lower() in {"none", "n/a", "na", "no"}:
            return []
        return [item.strip() for item in re.split(r",|;", explicit) if item.strip()]

    found: list[str] = []
    for keyword in ("photo", "photos", "police report", "repair estimate", "invoice"):
        if re.search(rf"\b{re.escape(keyword)}s?\s+attached\b", text, re.IGNORECASE):
            found.append(keyword)
    return list(dict.fromkeys(found))


def _infer_claim_type(text: str) -> str | None:
    if re.search(r"\bauto(?:mobile)?\b|\bvehicle\b|\bcollision\b", text, re.IGNORECASE):
        return "automobile"
    if re.search(r"\binjur(?:y|ies)\b|\bmedical\b", text, re.IGNORECASE):
        return "injury"
    if re.search(r"\bproperty\b", text, re.IGNORECASE):
        return "property"
    return None
