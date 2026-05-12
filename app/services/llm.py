from __future__ import annotations

import json
import os
import re
from typing import Any

import requests

from app.schemas import ClaimFields


DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")


SYSTEM_PROMPT = """You extract structured insurance FNOL data.
Return only valid JSON matching this shape:
{
  "policyInformation": {
    "policyNumber": string or null,
    "policyholderName": string or null,
    "effectiveDates": string or null
  },
  "incidentInformation": {
    "date": string or null,
    "time": string or null,
    "location": string or null,
    "description": string or null
  },
  "involvedParties": {
    "claimant": string or null,
    "thirdParties": [strings],
    "contactDetails": string or null
  },
  "assetDetails": {
    "assetType": string or null,
    "assetId": string or null,
    "estimatedDamage": number or null
  },
  "claimType": string or null,
  "attachments": [strings],
  "initialEstimate": number or null
}

Rules:
- Use null for fields you cannot find.
- Do not invent policy numbers, dates, names, estimates, or attachments.
- For ACORD forms, ignore legal warning pages and only use the claim/loss fields.
- Put the actual accident narrative in incidentInformation.description.
"""


class LocalLLMExtractor:
    def __init__(self, model: str = DEFAULT_MODEL, url: str = OLLAMA_URL) -> None:
        self.model = model
        self.url = url

    def extract(self, text: str) -> ClaimFields | None:
        if os.getenv("USE_LLM", "true").lower() in {"0", "false", "no"}:
            return None

        prompt = f"{SYSTEM_PROMPT}\n\nFNOL TEXT:\n{text[:12000]}"
        try:
            response = requests.post(
                self.url,
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0},
                },
                timeout=12,
            )
            response.raise_for_status()
            payload = response.json()
            raw = payload.get("response", "")
            data = _load_json_object(raw)
            return ClaimFields.model_validate(data)
        except Exception:
            return None


def _load_json_object(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))

