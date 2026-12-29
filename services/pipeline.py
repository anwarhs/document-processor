from __future__ import annotations
from pathlib import Path
from services.page import page_service
from concurrent import futures
from concurrent.futures import ProcessPoolExecutor

from helpers.file import file_helper
from helpers.ocr import ocr_helper
from helpers.pdf import pdf_helper
from models import default_settings, ocr_settings, page_text, page_summary

import atexit
import logging

import pymupdf
import pytesseract 

LOGGER = logging.getLogger(__name__)
SOURCE_DOCUMENT: pymupdf.Document | None = None
PAGE_WORKER: page_service | None = None

class document_pipeline:
    def __init__(self, source_file: Path, temp_dir: Path, default: default_settings, ocr: ocr_settings):
        self.source_file = source_file
        self.temp_dir = temp_dir
        self.default_settings = default
        self.ocr_settings = ocr

    def run(self, start: int, end: int) -> list[page_summary]:
        page_process_results = []
        # create ocrd pdf files folder
        ocr_pdf_dir = self.temp_dir / "pdfs"
        ocr_pdf_dir.mkdir(parents=True, exist_ok=True)

        with ProcessPoolExecutor(
            max_workers=self.default_settings.max_workers,
            initializer=_initialize_worker,
            initargs=(self.source_file, self.temp_dir, self.default_settings, self.ocr_settings),
        ) as executor:
            all_tasks = [
                executor.submit(_process_page, index, ocr_pdf_dir) for index in range(start, end + 1)
            ]
            
            for completed in futures.as_completed(all_tasks):
                try:
                    task_result = completed.result()
                    page_process_results.append(task_result)
                except (futures.CancelledError, RuntimeError, ValueError, OSError, IndexError):
                    LOGGER.error("Error occurred at chunk_processor -> run")
        
        # delete high and low images
        #file_helper.delete_directory(PAGE_WORKER.temp_dir)
        return page_process_results


def _initialize_worker(source_file: Path | str,
    temp_dir: Path | str, default_settings: default_settings, ocr_settings: ocr_settings):
        global PAGE_WORKER

        if default_settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = default_settings.tesseract_cmd  

        # create final images folder to store the high and low images to ocr
        images_dir = temp_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)
        _reopen_document(source_file)

        PAGE_WORKER = page_service(images_dir,
            ocr_settings.input_dpi, ocr_settings.output_dpi, ocr_settings.timeout_seconds)
        atexit.register(_close_document)


def _process_page(page_num: int, ocr_folder: Path) -> page_summary:
    # print(f"Processing page {page_num} in process {os.getpid()}")
    if SOURCE_DOCUMENT is None or PAGE_WORKER is None:
        raise RuntimeError("Worker was not initialized")

    page = SOURCE_DOCUMENT[page_num - 1]
    pg_result = PAGE_WORKER.run(page_num, page)
    # perform ocr - create high and low pdfs
    high_pdf = ocr_folder / f"{page_num}_high.pdf"
    ocr_helper.ocr_pdf(pg_result.high_image, high_pdf, PAGE_WORKER.high_dpi, "eng", PAGE_WORKER.timeout)
    low_pdf = ocr_folder / f"{page_num}_low.pdf"
    ocr_helper.ocr_pdf(pg_result.low_image, low_pdf, PAGE_WORKER.low_dpi, "eng", PAGE_WORKER.timeout)
    # extract page text from high resolution image - using Tesseract
    txt_file1 = ocr_folder / f"{page_num}_text_1.txt"
    pg_text = PAGE_WORKER.extract_text(pg_result.page_number, pg_result.high_image, PAGE_WORKER.timeout, True)
    _save_text(pg_text, txt_file1)
    '''
    # extract text from ocrpdf - using pymupdf library 
    txt_file2 = ocr_folder / f"{page_num}_text_2.txt"
    pg_text1 = PAGE_WORKER.extract_text_pdf(pg_result.page_number, high_pdf, 5)
    _save_text(pg_text1, txt_file2)
    '''
  
    # create entity maps
    # create page cache

    return page_summary(page_num, low_pdf, pg_text, pg_result.is_success, pg_result.error_message)
    

def _save_text(pg_text: tuple[page_text, ...], save_path: Path | str) -> None:
    target = Path(save_path)
    formatted_lines = [
        f"Page : {item.page_number:03d} | Line : {item.line_number:03d} | "
        f"Coords : {item.coordinates} | "
        f"Text : {item.text}"
        for item in pg_text
    ]
    target.write_text("\n".join(formatted_lines) + "\n", encoding="utf-8")


def _reopen_document(source_file: Path | str) -> None:
    global SOURCE_DOCUMENT
    if SOURCE_DOCUMENT is not None:
        SOURCE_DOCUMENT.close()
    if source_file:
        SOURCE_DOCUMENT = pdf_helper.open(source_file)


def _close_document() -> None:
    global SOURCE_DOCUMENT
    if SOURCE_DOCUMENT is not None:
        SOURCE_DOCUMENT.close()
        SOURCE_DOCUMENT = None