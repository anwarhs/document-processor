import atexit
import logging
from concurrent import futures
from concurrent.futures import ProcessPoolExecutor

import pymupdf
import pytesseract

from helpers.pdf import pdf_helper
from models import default_settings, ocr_settings, page_summary
from utils.page_processor import PageProcessor

logger = logging.getLogger(__name__)

SOURCE_DOC: pymupdf.Document | None = None
WORKER_PAGE_PROCESSOR: PageProcessor | None = None


class chunk_processor:
    def __init__(self, source_file: str, temp_dir: str, default: default_settings, ocr: ocr_settings):
        self.source_file = source_file
        self.temp_dir = temp_dir
        self.default_settings = default
        self.ocr_settings = ocr

    def run(self, start: int, end: int) -> list[page_summary]:
        # print(f"Processing pages {start} to {end}")
        chunk_results = []
        #pages = range(start, end + 1)
        with ProcessPoolExecutor(
            max_workers=self.default_settings.max_workers,
            initializer=_initialize_worker,
            initargs=(self.source_file, self.temp_dir, self.default_settings, self.ocr_settings),
        ) as executor:
            all_tasks = [
                executor.submit(_process_page, index)
                for index in range(start, end + 1)
            ]
            # executor.map(_process_page, pages, [temp_dir] * len(pages))
            for completed in futures.as_completed(all_tasks):
                try:
                    task_result = completed.result()
                    chunk_results.append(task_result)
                except (futures.CancelledError, RuntimeError, ValueError, OSError, IndexError):
                    logger.exception(
                        "Error occurred at chunk_processor -> run"
                    )
        return chunk_results


def _initialize_worker(
    source_path: str, temp_dir:str, default_settings: default_settings, ocr_settings: ocr_settings
):
    global WORKER_PAGE_PROCESSOR

    if default_settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = default_settings.tesseract_cmd

    # SOURCE_DOC = pdf_helper.open(source_path)
    _reopen_document(source_path)
    WORKER_PAGE_PROCESSOR = PageProcessor(temp_dir, ocr_settings)
    atexit.register(_close_document)


def _process_page(page_num: int) -> page_summary:
    try:
        # print(f"Processing page {page_num} in process {os.getpid()}")
        if SOURCE_DOC is None or WORKER_PAGE_PROCESSOR is None:
            raise RuntimeError("Worker was not initialized")

        page = SOURCE_DOC[page_num - 1]
        result = WORKER_PAGE_PROCESSOR.process(page_num, page)
        return result
    except (RuntimeError, ValueError, OSError, IndexError) as exc:
        return page_summary(
            page_num,
            "",
            False,
            f"Error occurred at worker -> _process_page : {exc}",
        )


def _reopen_document(source_path: str) -> None:
    global SOURCE_DOC
    if SOURCE_DOC is not None:
        SOURCE_DOC.close()
    if source_path:
        SOURCE_DOC = pdf_helper.open(source_path)


def _close_document() -> None:
    global SOURCE_DOC
    if SOURCE_DOC is not None:
        SOURCE_DOC.close()
        SOURCE_DOC = None
