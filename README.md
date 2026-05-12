# Autonomous Insurance Claims Processing Agent

Lightweight FNOL processing pipeline for the Synapx assessment. It accepts a PDF or TXT claim file, extracts text, structures the required fields, checks missing mandatory data, applies deterministic routing rules, and returns the required JSON response.

## Approach

```text
Upload PDF/TXT
-> extract text with pdfplumber / pdftotext
-> OCR fallback with Tesseract for scanned PDFs
-> remove ACORD legal boilerplate
-> structure fields with a local Ollama LLM when available
-> fallback regex parser when the LLM is unavailable
-> validate mandatory fields
-> apply routing rules in Python
-> return JSON
```

The LLM is used only for messy document understanding. Validation and routing are plain Python so the business rules are predictable and testable.

## Routing Rules

The app returns one route:

- `Investigation Flag` when the accident description contains `fraud`, `inconsistent`, or `staged`
- `Manual review` when any mandatory field is missing
- `Specialist Queue` when `claimType` is `injury`
- `Fast-track` when estimated damage is below `25,000`
- `Standard Review` otherwise

Fraud keywords are checked only against the extracted accident description, not the whole PDF. This avoids false positives from ACORD legal warning pages.

## Run Locally

```bash
python3 -m pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload
```

Then open:

```text
http://127.0.0.1:8000
```

The upload UI sends raw file bytes to avoid requiring `python-multipart`.

## Optional Local LLM

Install and run Ollama, then pull a model:

```bash
ollama pull llama3.1:8b
ollama serve
```

The app uses:

```bash
OLLAMA_MODEL=llama3.1:8b
OLLAMA_URL=http://localhost:11434/api/generate
```

Disable LLM extraction and use only the deterministic fallback parser:

```bash
USE_LLM=false python3 -m uvicorn app.main:app --reload
```

## API

```bash
curl -X POST http://127.0.0.1:8000/api/process \
  -H "Content-Type: application/pdf" \
  -H "X-Filename: claim.pdf" \
  --data-binary "@/path/to/claim.pdf"
```

Response:

```json
{
  "extractedFields": {},
  "missingFields": [],
  "recommendedRoute": "",
  "reasoning": ""
}
```

## Tests

```bash
python3 -m pytest
```

