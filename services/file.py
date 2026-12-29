from pathlib import Path
from helpers.file import file_helper
from helpers.pdf import pdf_helper
from models import process_summary
from config import app_settings
from services.pipeline import document_pipeline


class file_service:
    def __init__(self, settings: app_settings, folder: Path):
        self.app_settings = settings
        self.root_folder = folder

    def run(self, pdf_path: Path) -> process_summary:
        file_id = file_helper.get_file_name_without_extension(pdf_path)
        # create a temporary directory for processing the file
        temp_dir = self.root_folder / file_id
        temp_dir.mkdir(parents=True, exist_ok=True)
        try:               
            # get page count of the document
            page_count = pdf_helper.page_count(pdf_path)
            print(f"Page count for {pdf_path}: {page_count}")
            if page_count == 0:
                print(f"No pages found in the document: {pdf_path}")
                return process_summary(file_id, 0, is_success=True)

            # create page chunks
            page_chunks = pdf_helper.create_chunks(1, page_count, self.app_settings.default.page_chunk_size)
            # Process each chunk of pages
            pg_results = []
            pipeline = document_pipeline(pdf_path, temp_dir, self.app_settings.default, self.app_settings.ocr)
            for idx, (start_page, end_page) in enumerate(page_chunks, start=1):
                result = pipeline.run(start_page, end_page)
                pg_results.extend(result)

            # Merge page results to generate the final pdf
            # TODO: add validation for failures 
            pdf_files = []
            for _, pg in enumerate(sorted(pg_results, key=lambda u: u.page_number)):
                pdf_files.append(pg.ocr_pdf)

            ocr_pdf = file_helper.join_paths(temp_dir, f"{file_id}_ocr.pdf")
            pdf_helper.merge(pdf_files, ocr_pdf)
            repair_pdf = file_helper.join_paths(temp_dir, f"{file_id}_repair.pdf")
            pdf_helper.repair(ocr_pdf, repair_pdf)
            linear_pdf = file_helper.join_paths(temp_dir, f"{file_id}_linear.pdf")
            pdf_helper.linearize(ocr_pdf, linear_pdf)
            pdf_helper.validate_linearize(linear_pdf)

            return process_summary(file_id, page_count, is_success=True)
        except Exception as exc:
            print("Error occurred while processing the file %s \n %s", pdf_path, exc)
            return process_summary(file_id, is_success=False)
        finally:
            #self._cleanup(temp_dir)
            pass


    def _cleanup(self, path: str) -> None:
        try:
            file_helper.delete_directory(path)
        except Exception:
            print("Error occurred while cleaning up directory %s", path)