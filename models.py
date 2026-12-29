from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path


class ProcessMode(IntEnum):
    NONE = 0
    LOCAL = 1
    S3 = 2
    SQS = 3


@dataclass
class default_settings:
    application_name: str
    page_chunk_size: int
    max_workers: int
    tesseract_cmd: str
    poppler_path: str


@dataclass
class ocr_settings:
    language: str
    input_dpi: int
    output_dpi: int
    jpeg_quality: int
    png_quality: int
    timeout_seconds: int


@dataclass
class local_settings:
    file_path: str
    module_name: str
    file_name: str


@dataclass
class s3_settings:
    bucket_name: str
    object_key: str
    module_name: str
    file_name: str


@dataclass
class sqs_settings:
    queue_url: str
    queue_name: str


@dataclass
class test_settings:
    process_mode: int
    mode: ProcessMode = field(init=False)

    def __post_init__(self):
        self.mode = self.get_mode(self.process_mode)

    @staticmethod
    def get_mode(mode: int) -> ProcessMode:
        match mode:
            case 1:
                return ProcessMode.LOCAL
            case 2:
                return ProcessMode.S3
            case 3:
                return ProcessMode.SQS
            case _:
                return ProcessMode.NONE


@dataclass
class aws_settings:
    region: str = "us-east-1"


@dataclass(slots=True)
class process_summary:
    file_id: str
    page_count: int = 0
    pages_succeeded: int = 0
    pages_failed: int = 0
    is_success: bool = False
    uploaded_keys: list[str] = field(default_factory=list)
    failed_pages: list[int] = field(default_factory=list)


@dataclass(slots=True)
class page_details:
    page_number: int
    orientation: int
    rotate_angle: float
    skew_angle: float
    is_rotated: bool = field(init=False)
    is_skewed: bool = field(init=False)

    def __post_init__(self):
        self.is_rotated = self.orientation > 0 and self.orientation != 180
        self.is_skewed = abs(self.skew_angle) != 0.0


@dataclass(frozen=True, slots=True)
class page_text:
    page_number: int
    line_number: int
    text: str
    coordinates: str


@dataclass(frozen=True, slots=True)
class page_summary:
    page_number: int
    ocr_pdf: Path | str
    text: tuple[page_text, ...]
    is_success: bool = False
    error_message: str = ""

@dataclass(frozen=True, slots=True)
class page_result:
    page_number: int
    high_image: Path | str
    low_image: Path | str
    is_success: bool = False
    error_message: str = ""
