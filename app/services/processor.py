from __future__ import annotations

from app.schemas import ProcessingResult
from app.services.extraction import extract_text_from_upload
from app.services.llm import LocalLLMExtractor
from app.services.parser import fallback_extract_fields
from app.services.preprocess import clean_claim_text
from app.services.routing import build_result


class ClaimProcessor:
    def __init__(self, llm_extractor: LocalLLMExtractor | None = None) -> None:
        self.llm_extractor = llm_extractor or LocalLLMExtractor()

    def process_upload(self, content: bytes, filename: str) -> ProcessingResult:
        raw_text = extract_text_from_upload(content, filename)
        return self.process_text(raw_text)

    def process_text(self, text: str) -> ProcessingResult:
        clean_text = clean_claim_text(text)
        fields = self.llm_extractor.extract(clean_text) or fallback_extract_fields(clean_text)
        return build_result(fields)

