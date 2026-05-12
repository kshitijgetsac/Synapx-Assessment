from __future__ import annotations

import re
from typing import Any

from app.schemas import ClaimFields, ProcessingResult, Route


MANDATORY_FIELDS = {
    "policyInformation.policyNumber": ("policy_information", "policy_number"),
    "policyInformation.policyholderName": ("policy_information", "policyholder_name"),
    "policyInformation.effectiveDates": ("policy_information", "effective_dates"),
    "incidentInformation.date": ("incident_information", "date"),
    "incidentInformation.time": ("incident_information", "time"),
    "incidentInformation.location": ("incident_information", "location"),
    "incidentInformation.description": ("incident_information", "description"),
    "involvedParties.claimant": ("involved_parties", "claimant"),
    "involvedParties.contactDetails": ("involved_parties", "contact_details"),
    "assetDetails.assetType": ("asset_details", "asset_type"),
    "assetDetails.assetId": ("asset_details", "asset_id"),
    "assetDetails.estimatedDamage": ("asset_details", "estimated_damage"),
    "claimType": ("claim_type",),
    "attachments": ("attachments",),
    "initialEstimate": ("initial_estimate",),
}

FRAUD_TERMS = re.compile(r"\b(fraud|fraudulent|inconsistent|staged)\b", re.IGNORECASE)


def build_result(fields: ClaimFields) -> ProcessingResult:
    missing = find_missing_fields(fields)
    route, reasoning = recommend_route(fields, missing)
    return ProcessingResult.model_validate(
        {
            "extractedFields": fields.to_output_dict(),
            "missingFields": missing,
            "recommendedRoute": route,
            "reasoning": reasoning,
        }
    )


def find_missing_fields(fields: ClaimFields) -> list[str]:
    missing: list[str] = []
    for public_name, path in MANDATORY_FIELDS.items():
        value = _get_nested(fields, path)
        if _is_missing(value):
            missing.append(public_name)
    return missing


def recommend_route(fields: ClaimFields, missing_fields: list[str]) -> tuple[Route, str]:
    description = fields.incident_information.description or ""
    claim_type = (fields.claim_type or "").lower()
    estimate = fields.asset_details.estimated_damage or fields.initial_estimate

    if FRAUD_TERMS.search(description):
        return (
            Route.INVESTIGATION_FLAG,
            "The accident description contains an investigation keyword, so the claim should be reviewed by the investigation workflow.",
        )

    if missing_fields:
        return (
            Route.MANUAL_REVIEW,
            f"{len(missing_fields)} mandatory field(s) are missing, so the claim needs manual completion before automated routing.",
        )

    if "injury" in claim_type:
        return (
            Route.SPECIALIST_QUEUE,
            "The claim type is injury, which requires specialist handling.",
        )

    if estimate is not None and estimate < 25000:
        return (
            Route.FAST_TRACK,
            "The estimated damage is below 25,000 and all mandatory fields are present.",
        )

    return (
        Route.STANDARD_REVIEW,
        "The claim is complete but does not qualify for fast-track, investigation, or specialist routing.",
    )


def _get_nested(value: Any, path: tuple[str, ...]) -> Any:
    current = value
    for item in path:
        current = getattr(current, item, None)
        if current is None:
            return None
    return current


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    if isinstance(value, (list, dict)) and not value:
        return True
    return False

