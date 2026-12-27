import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from models import (
    aws_settings,
    default_settings,
    local_settings,
    ocr_settings,
    test_settings,
)


@dataclass
class app_settings:
    aws: aws_settings
    default: default_settings
    ocr: ocr_settings
    local: local_settings
    test: test_settings


"""Load settings from APPSETTINGS_PATH or default appsettings.json."""


def load_settings(json_path: Path) -> app_settings:
    raw = _load_json(json_path)
    aws_raw = raw.get("aws", {})
    default_raw = raw.get("default_settings", {})
    ocr_raw = raw.get("ocr_settings", {})
    local_raw = raw.get("local_settings", {})
    test_raw = raw.get("test_settings", {})

    settings = app_settings(
        aws=_parse_aws_settings(aws_raw),
        default=_parse_default_settings(default_raw),
        ocr=_parse_ocr_settings(ocr_raw),
        local=_parse_local_settings(local_raw),
        test=_parse_test_settings(test_raw),
    )
    return settings


def _load_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _parse_default_settings(raw: Any) -> default_settings:
    return default_settings(
        application_name=os.environ.get(
            "APPLICATION_NAME", raw.get("application_name", "PDF Processor")
        ),
        page_chunk_size=int(
            os.environ.get("PAGE_CHUNK_SIZE", raw.get("page_chunk_size", 100))
        ),
        max_workers=int(os.environ.get("MAX_WORKERS", raw.get("max_workers", 10))),
        tesseract_cmd=os.environ.get("TESSERACT_CMD", raw.get("tesseract_cmd", "")),
        poppler_path=os.environ.get("POPLER_PATH", raw.get("poppler_path", "")),
    )


def _parse_ocr_settings(raw: Any) -> ocr_settings:
    return ocr_settings(
        language=os.environ.get("OCR_LANGUAGE", raw.get("language", "eng")),
        input_dpi=int(os.environ.get("OCR_INPUT_DPI", raw.get("input_dpi", 300))),
        output_dpi=int(os.environ.get("OCR_OUTPUT_DPI", raw.get("output_dpi", 100))),
        jpeg_quality=int(
            os.environ.get("OCR_JPEG_QUALITY", raw.get("jpeg_quality", 75))
        ),
        png_quality=int(os.environ.get("OCR_PNG_QUALITY", raw.get("png_quality", 10))),
        timeout_seconds=int(
            os.environ.get("OCR_TIMEOUT_SECONDS", raw.get("timeout_seconds", 120))
        ),
    )


def _parse_aws_settings(raw: Any) -> aws_settings:
    return aws_settings(
        region=os.environ.get("AWS_REGION", raw.get("region", "us-east-1"))
    )


def _parse_local_settings(raw: Any) -> local_settings:
    return local_settings(
        file_path=os.environ.get("FILE_PATH", raw.get("file_path", "")),
        module_name=os.environ.get("MODULE_NAME", raw.get("module_name", "")),
        file_name=os.environ.get("FILE_NAME", raw.get("file_name", "")),
    )


def _parse_test_settings(raw: Any) -> test_settings:
    return test_settings(
        process_mode=int(os.environ.get("PROCESS_MODE", raw.get("process_mode", 1)))
    )
