import logging

from helpers.file import file_helper
from helpers.pdf import pdf_helper
from models import process_summary
from utils.worker import chunk_processor

logger = logging.getLogger(__name__)


class FileProcessor:
    def __init__(self, app_settings, root_folder):
        self.app_settings = app_settings
        self.root_folder = root_folder

    def process_file(self, input_file) -> process_summary:
        file_id = file_helper.get_file_name_without_extension(input_file)
        summary = process_summary(file_id=file_id)
        try:
            # create a temporary directory for processing the file
            temp_dir = file_helper.join_paths(self.root_folder, file_id)
            file_helper.create_directory(temp_dir)
            # get page count of the document
            page_count = pdf_helper.page_count(input_file)
            summary.page_count = page_count
            logger.info(f"Page count for {input_file}: {page_count}")
            if page_count == 0:
                logger.warning(f"No pages found in the document: {input_file}")
                summary.is_success = False
                self.cleanup(temp_dir)
                return summary

            pg_results = []
            # create chunks of pages to process
            processor = chunk_processor(
                input_file,  temp_dir, self.app_settings.default, self.app_settings.ocr
            )
            page_chunks = pdf_helper.create_chunks(
                1, page_count, self.app_settings.default.page_chunk_size
            )
            # Process each chunk of pages
            for idx, (start_page, end_page) in enumerate(page_chunks, start=1):
                result = processor.run(start_page, end_page)
                pg_results.extend(result)

            # Merge page results to generate the final pdf
            pdf_files = []
            for _, pg in enumerate(sorted(pg_results, key=lambda u: u.page_number)):
                pdf_files.append(pg.ocr_pdf)
                # print(f"{pg.page_number} {pg.is_success} ({pg.ocr_pdf})")
                # TODO: add validation for failures and add actual page

            ocr_pdf = file_helper.join_paths(temp_dir, f"{file_id}_ocr.pdf")
            pdf_helper.merge(pdf_files, ocr_pdf)
            repair_pdf = file_helper.join_paths(temp_dir, f"{file_id}_repair.pdf")
            pdf_helper.repair(ocr_pdf, repair_pdf)
            linear_pdf = file_helper.join_paths(temp_dir, f"{file_id}_linear.pdf")
            pdf_helper.linearize(ocr_pdf, linear_pdf)
            pdf_helper.validate_linearize(linear_pdf)

            # delete page files - remove this 
            for file_path in pdf_files:
                file_helper.delete_file(file_path)

            # self._cleanup(temp_dir)
            summary.is_success = True
        except Exception:
            logger.exception("Error occurred while processing file %s", input_file)
            summary.is_success = False
        return summary

    def _cleanup(self, path: str) -> None:
        try:
            file_helper.delete_directory(path)
        except Exception:
            logger.exception("Error occurred while cleaning up directory %s", path)
