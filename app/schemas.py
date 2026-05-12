from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Route(str, Enum):
    FAST_TRACK = "Fast-track"
    MANUAL_REVIEW = "Manual review"
    INVESTIGATION_FLAG = "Investigation Flag"
    SPECIALIST_QUEUE = "Specialist Queue"
    STANDARD_REVIEW = "Standard Review"


class PolicyInformation(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    policy_number: str | None = Field(default=None, alias="policyNumber")
    policyholder_name: str | None = Field(default=None, alias="policyholderName")
    effective_dates: str | None = Field(default=None, alias="effectiveDates")


class IncidentInformation(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    date: str | None = None
    time: str | None = None
    location: str | None = None
    description: str | None = None


class InvolvedParties(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    claimant: str | None = None
    third_parties: list[str] = Field(default_factory=list, alias="thirdParties")
    contact_details: str | None = Field(default=None, alias="contactDetails")


class AssetDetails(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    asset_type: str | None = Field(default=None, alias="assetType")
    asset_id: str | None = Field(default=None, alias="assetId")
    estimated_damage: float | None = Field(default=None, alias="estimatedDamage")


class ClaimFields(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    policy_information: PolicyInformation = Field(
        default_factory=PolicyInformation,
        alias="policyInformation",
    )
    incident_information: IncidentInformation = Field(
        default_factory=IncidentInformation,
        alias="incidentInformation",
    )
    involved_parties: InvolvedParties = Field(
        default_factory=InvolvedParties,
        alias="involvedParties",
    )
    asset_details: AssetDetails = Field(
        default_factory=AssetDetails,
        alias="assetDetails",
    )
    claim_type: str | None = Field(default=None, alias="claimType")
    attachments: list[str] = Field(default_factory=list)
    initial_estimate: float | None = Field(default=None, alias="initialEstimate")

    def to_output_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True, exclude_none=True)


class ProcessingResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    extracted_fields: dict[str, Any] = Field(alias="extractedFields")
    missing_fields: list[str] = Field(alias="missingFields")
    recommended_route: Route = Field(alias="recommendedRoute")
    reasoning: str

