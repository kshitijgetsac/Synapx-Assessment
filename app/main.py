from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.services.extraction import ExtractionError
from app.services.processor import ClaimProcessor


app = FastAPI(title="Autonomous Insurance Claims Processing Agent")
processor = ClaimProcessor()


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return HTML


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/process")
async def process_claim(
    request: Request,
    x_filename: str = Header(default="claim.pdf"),
) -> dict:
    content = await request.body()
    if not content:
        raise HTTPException(status_code=400, detail="Upload a non-empty PDF or TXT file.")
    try:
        result = processor.process_upload(content, x_filename)
    except ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result.model_dump(by_alias=True)


HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Claims Processing Agent</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #202124;
      --muted: #5f6368;
      --line: #dadce0;
      --panel: #f7f8fa;
      --accent: #176b87;
      --accent-strong: #0f4c5c;
      --warn: #9a3412;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--ink);
      background: #ffffff;
    }
    main {
      width: min(1120px, calc(100vw - 32px));
      margin: 32px auto;
      display: grid;
      gap: 24px;
    }
    header {
      display: flex;
      justify-content: space-between;
      align-items: end;
      gap: 16px;
      border-bottom: 1px solid var(--line);
      padding-bottom: 18px;
    }
    h1 {
      margin: 0;
      font-size: 28px;
      line-height: 1.15;
      letter-spacing: 0;
    }
    .subhead {
      color: var(--muted);
      margin: 8px 0 0;
      max-width: 680px;
      line-height: 1.5;
    }
    .status {
      min-width: 144px;
      padding: 8px 10px;
      border: 1px solid var(--line);
      border-radius: 6px;
      color: var(--muted);
      text-align: center;
      font-size: 14px;
      background: var(--panel);
    }
    .workspace {
      display: grid;
      grid-template-columns: minmax(280px, 360px) 1fr;
      gap: 24px;
      align-items: start;
    }
    section {
      min-width: 0;
    }
    .panel {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
      background: #fff;
    }
    .dropzone {
      display: grid;
      place-items: center;
      min-height: 190px;
      border: 1.5px dashed #8aa6b0;
      border-radius: 8px;
      background: #f5fafb;
      text-align: center;
      padding: 20px;
      cursor: pointer;
    }
    .dropzone strong { color: var(--accent-strong); }
    input[type="file"] { display: none; }
    button {
      width: 100%;
      border: 0;
      border-radius: 6px;
      background: var(--accent);
      color: white;
      font-weight: 700;
      padding: 12px 14px;
      margin-top: 14px;
      cursor: pointer;
    }
    button:disabled {
      opacity: .55;
      cursor: not-allowed;
    }
    .filename {
      margin-top: 12px;
      color: var(--muted);
      overflow-wrap: anywhere;
      font-size: 14px;
    }
    .error {
      color: var(--warn);
      margin-top: 12px;
      min-height: 20px;
      line-height: 1.4;
    }
    pre {
      margin: 0;
      min-height: 460px;
      overflow: auto;
      white-space: pre-wrap;
      word-break: break-word;
      background: #111827;
      color: #e5e7eb;
      border-radius: 8px;
      padding: 18px;
      line-height: 1.5;
      font-size: 13px;
    }
    @media (max-width: 820px) {
      header, .workspace { grid-template-columns: 1fr; display: grid; }
      header { align-items: start; }
      .status { width: 100%; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>Autonomous Insurance Claims Processing Agent</h1>
        <p class="subhead">Upload an FNOL PDF or TXT file to extract claim fields, detect missing data, classify the workflow, and return the required JSON.</p>
      </div>
      <div class="status" id="status">Ready</div>
    </header>
    <div class="workspace">
      <section class="panel">
        <label class="dropzone" for="file">
          <span><strong>Choose a claim file</strong><br>PDF or TXT</span>
        </label>
        <input id="file" type="file" accept=".pdf,.txt,text/plain,application/pdf">
        <button id="process" disabled>Process claim</button>
        <div class="filename" id="filename">No file selected</div>
        <div class="error" id="error"></div>
      </section>
      <section>
        <pre id="output">{
  "extractedFields": {},
  "missingFields": [],
  "recommendedRoute": "",
  "reasoning": ""
}</pre>
      </section>
    </div>
  </main>
  <script>
    const fileInput = document.getElementById("file");
    const processButton = document.getElementById("process");
    const filename = document.getElementById("filename");
    const output = document.getElementById("output");
    const status = document.getElementById("status");
    const error = document.getElementById("error");

    fileInput.addEventListener("change", () => {
      const file = fileInput.files[0];
      processButton.disabled = !file;
      filename.textContent = file ? file.name : "No file selected";
      error.textContent = "";
    });

    processButton.addEventListener("click", async () => {
      const file = fileInput.files[0];
      if (!file) return;

      status.textContent = "Processing";
      processButton.disabled = true;
      error.textContent = "";

      try {
        const bytes = await file.arrayBuffer();
        const response = await fetch("/api/process", {
          method: "POST",
          headers: {
            "Content-Type": file.type || "application/octet-stream",
            "X-Filename": file.name
          },
          body: bytes
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "Could not process the claim.");
        }
        output.textContent = JSON.stringify(data, null, 2);
        status.textContent = data.recommendedRoute || "Complete";
      } catch (err) {
        error.textContent = err.message;
        status.textContent = "Needs attention";
      } finally {
        processButton.disabled = false;
      }
    });
  </script>
</body>
</html>
"""
