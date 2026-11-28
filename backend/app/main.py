"""FastAPI Backend for PMX to BPMN Converter."""

import os
from pathlib import Path
from urllib.parse import quote
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response

from app.config import settings
from app.generator.bpmn_xml import generate_bpmn_xml
from app.mapping.engine import map_to_bpmn
from app.parser.pmx_parser import PMXParseError, parse_pmx_bytes
from app.reporting.report import ConversionResponse, build_conversion_report
from app.validation.validator import validate_bpmn_xml

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def _read_and_validate_upload(file: UploadFile) -> tuple[str, bytes]:
    filename = file.filename or "upload.pmx"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file extension '{ext}'. Allowed extensions: {', '.join(settings.allowed_extensions)}.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_bytes // (1024 * 1024)} MB.",
        )
    return filename, content


def _run_conversion_pipeline(filename: str, content: bytes) -> ConversionResponse:
    try:
        intermediate = parse_pmx_bytes(content)
    except PMXParseError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    mapped = map_to_bpmn(intermediate)
    bpmn_xml = generate_bpmn_xml(mapped)
    validation_issues = validate_bpmn_xml(bpmn_xml)
    report = build_conversion_report(filename, intermediate, mapped, validation_issues)

    return ConversionResponse(
        success=report.error_count == 0,
        bpmn_xml=bpmn_xml,
        report=report,
    )


@app.get("/")
def serve_ui() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}


@app.post("/api/convert", response_model=ConversionResponse)
async def convert_pmx(file: UploadFile = File(...)) -> ConversionResponse:
    filename, content = await _read_and_validate_upload(file)
    return _run_conversion_pipeline(filename, content)


@app.post("/api/convert/download")
async def convert_and_download(file: UploadFile = File(...)) -> Response:
    filename, content = await _read_and_validate_upload(file)
    result = _run_conversion_pipeline(filename, content)

    base_name = os.path.splitext(filename)[0]
    download_name = f"{base_name}.bpmn"
    encoded_name = quote(download_name)

    return Response(
        content=result.bpmn_xml.encode("utf-8"),
        media_type="application/xml",
        headers={
            "Content-Disposition": f'attachment; filename="converted.bpmn"; filename*=UTF-8\'\'{encoded_name}'
        },
    )
