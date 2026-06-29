# Bill Extractor API

Private FastAPI service for extracting structured bill data from uploaded PDFs
and images. The service renders PDFs, runs local OCR with PaddleOCR, sends the
OCR text to a private vLLM-compatible chat completion endpoint, validates the
model output with Pydantic, and returns normalized JSON.

The intended deployment model is internal/private infrastructure. Uploaded
documents, OCR text, and extracted financial data should not be sent to external
LLM APIs.

## Current API

- `GET /`
  - Returns application name, version, and status.
- `GET /health`
  - Returns OCR configuration and vLLM connectivity status.
- `POST /v1/bills/extract`
  - Accepts one uploaded file named `file`.
  - Supported extensions: `.pdf`, `.jpg`, `.jpeg`, `.png`, `.jfif`.
- `POST /v1/bills/extract-batch`
  - Accepts multiple uploaded files named `files`.
  - Returns a per-file success or error result.

If `API_KEY` is configured, extraction routes require the `X-API-Key` header.
If `API_KEY` is unset, the API runs without authentication for local
development.

## Requirements

- Python `>=3.10,<3.13`
- A vLLM server exposing an OpenAI-compatible API
- PaddleOCR runtime dependencies

Python 3.14 is intentionally excluded because several pinned OCR/PDF packages
may require source builds or unavailable native toolchains on that version.

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Or, with `uv`:

```powershell
uv sync --extra dev
```

## Configuration

Settings are loaded from environment variables and an optional `.env` file.

| Variable | Default | Description |
| --- | --- | --- |
| `API_KEY` | unset | Optional internal API key required as `X-API-Key` when set. |
| `LOG_LEVEL` | `INFO` | Python logging level. |
| `LOG_FORMAT` | `json` | Use `json` for structured logs or another value for plain logs. |
| `MAX_FILE_SIZE_MB` | `20` | Maximum uploaded file size. |
| `MAX_BATCH_SIZE` | `10` | Maximum files accepted by batch extraction. |
| `VLLM_BASE_URL` | `http://vllm:8000/v1` | OpenAI-compatible vLLM base URL. |
| `VLLM_MODEL_NAME` | `qwen` | Model name sent to vLLM. |
| `VLLM_TIMEOUT_SECONDS` | `60.0` | Extraction request timeout. |
| `VLLM_HEALTH_TIMEOUT_SECONDS` | `5.0` | Health-check timeout. |
| `OCR_LANGUAGE` | `en` | PaddleOCR language. |
| `OCR_USE_ANGLE_CLS` | `true` | Enables PaddleOCR angle classifier. |
| `PDF_RENDER_DPI` | `200` | DPI used when rendering PDF pages. |
| `MIN_OCR_TEXT_CHARS` | `20` | Minimum usable OCR text before failing extraction. |
| `LLM_PROMPT_MAX_OCR_CHARS` | `12000` | Maximum OCR text included in the LLM prompt. |

Example `.env`:

```env
API_KEY=change-me
VLLM_BASE_URL=http://localhost:8000/v1
VLLM_MODEL_NAME=qwen
LOG_LEVEL=INFO
LOG_FORMAT=json
MAX_FILE_SIZE_MB=20
MAX_BATCH_SIZE=10
```

## Run Locally

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open the generated docs at:

```text
http://127.0.0.1:8000/docs
```

## Example Requests

Health:

```powershell
curl.exe http://127.0.0.1:8000/health
```

Single extraction without `API_KEY`:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/bills/extract `
  -F "file=@C:\path\to\bill.pdf"
```

Single extraction with `API_KEY`:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/bills/extract `
  -H "X-API-Key: change-me" `
  -F "file=@C:\path\to\bill.pdf"
```

Batch extraction:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/bills/extract-batch `
  -F "files=@C:\path\to\bill-1.pdf" `
  -F "files=@C:\path\to\bill-2.jpg"
```

## Response Shape

Successful extraction responses include:

- `request_id`
- `data`
- `confidence_score`
- `metadata`
- `validation_warnings`

Errors use a stable envelope:

```json
{
  "request_id": "request-id",
  "error": {
    "code": "unsupported_file_type",
    "message": "Unsupported file extension: txt.",
    "stage": "upload",
    "filename_hash": "..."
  }
}
```

Batch extraction returns one result per file. A bad file does not fail the
entire batch.

## Tests

Run the test suite:

```powershell
pytest tests
```

Run linting:

```powershell
ruff check app tests
```

The tests mock vLLM/OCR/PDF-heavy boundaries, so they can run without a GPU,
real model weights, or real government documents.

## Docker

Build the API image:

```powershell
docker compose build api
```

Run only the API container:

```powershell
docker compose up api
```

In this mode, configure `VLLM_BASE_URL` to point at an existing
OpenAI-compatible vLLM endpoint.

Run the API with the bundled vLLM service profile:

```powershell
docker compose --profile vllm up --build
```

The vLLM service expects model files under `./models` and serves the path set by
`VLLM_MODEL_PATH`, defaulting to `/models/model` inside the container. GPU
access requires Docker with NVIDIA container runtime support.

The API is exposed on `http://127.0.0.1:${API_PORT:-8000}`. The vLLM service is
only exposed to the internal compose network.

## Project Layout

```text
app/
  api/          FastAPI routers and request dependencies
  core/         configuration, security, errors
  pipeline/     document storage, PDF rendering, OCR, LLM, validation
  schemas/      Pydantic response and bill-data schemas
  utils/        hashing, JSON parsing, timing helpers
tests/          unit and API tests
models/         local model weight mount point, ignored by git
outputs/        optional generated output/audit location, ignored by git
```

## Notes

- Do not commit uploaded bills, OCR text, extracted outputs, logs, or model
  weights.
- `Accomodation/` and local sample documents are ignored because they may
  contain private data.
