from pathlib import Path

import pikepdf
import pymupdf
from PIL import Image


class pdf_helper:
    @staticmethod
    def open(path: str | Path, password: str | None = None) -> pymupdf.Document:
        document = pymupdf.open(path)
        if document.is_encrypted and not document.authenticate(password or ""):
            document.close()
            raise RuntimeError(f"Could not decrypt input PDF: {path}")
        return document

    @staticmethod
    def page_count(path: str | Path, password: str | None = None) -> int:
        with pdf_helper.open(path, password) as document:
            return document.page_count

    @staticmethod
    def save_page_to_image(page: pymupdf.Page, save_location: Path | str, dpi: int) -> None:
        pixmap = (
            page.get_pixmap(colorspace=pymupdf.csRGB, alpha=False)
            if dpi == 0
            else page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
        )
        try:
            pixmap.save(save_location)
        finally:
            # pixmap = None  # Ensure pixmap is released to free memory
            del pixmap  # Explicitly delete the pixmap object to free memory

    @staticmethod
    def create_zoom_image(
        page: pymupdf.Page, save_location: Path | str, zoom_factor: float = 2
    ) -> None:
        matrix = pymupdf.Matrix(zoom_factor, zoom_factor)
        pixmap = page.get_pixmap(matrix=matrix)
        try:
            pixmap.save(save_location)
        finally:
            # pixmap = None  # Ensure pixmap is released to free memory
            del pixmap  # Explicitly delete the pixmap object to free memory

    @staticmethod
    def render_page_to_image(
        page: pymupdf.Page, page_number: int, dpi: int
    ) -> Image.Image:
        rect = page.rect
        if rect.width <= 0 or rect.height <= 0:
            raise ValueError(f"Page {page_number} has invalid dimensions: {rect}")

        pixmap = (
            page.get_pixmap(colorspace=pymupdf.csRGB, alpha=False)
            if dpi == 0
            else page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
        )
        try:
            return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        finally:
            del pixmap  # Explicitly delete the pixmap object to free memory

    @staticmethod
    def image_to_pdf(image_path: str, output_pdf_path: Path | str, dpi: int = 100) -> None:
        with Image.open(image_path) as image:
            width_points = image.width * 72 / dpi
            height_points = image.height * 72 / dpi
        document = pymupdf.open()
        try:
            page = document.new_page(width=width_points, height=height_points)
            page.insert_image(page.rect, filename=str(image_path))
            document.save(output_pdf_path, deflate=True, garbage=3)
        finally:
            document.close()

    @staticmethod
    def merge(pdf_files: list[str], out_pdf: str) -> None:
        merged_pdf = pymupdf.open()
        for file_path in pdf_files:
            with pymupdf.open(file_path) as doc:
                merged_pdf.insert_pdf(doc)

        # garbage=4 deduplicates objects; deflate=True compresses streams;
        # merged_pdf.ez_save(out_pdf)
        merged_pdf.save(
            out_pdf,
            clean=True,
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
        )
        merged_pdf.close()

    @staticmethod
    def repair(in_file: str, out_file: str) -> None:
        doc = pymupdf.open(in_file)
        doc.save(out_file, clean=True, deflate=True)
        doc.close()

    @staticmethod
    def linearize(in_file: str, out_file: str) -> None:
        # Equivalent to running `qpdf --linearize input.pdf output.pdf` via CLI
        # job = Job(['pikepdf', '--linearize', in_file, out_file])
        # job.run()
        with pikepdf.open(in_file) as pdf:
            pdf.save(
                out_file,
                linearize=True,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
            )

    @staticmethod
    def validate_linearize(in_file: str) -> None:
        # Verify the result
        with pikepdf.open(in_file) as pdf:
            print("Is linearized:", pdf.is_linearized)
            print("Linearization valid:", pdf.check_linearization())

    @staticmethod
    def create_chunks(start: int, end: int, chunk_size: int) -> list[tuple[int, int]]:
        return [
            (i, min(i + chunk_size - 1, end)) for i in range(start, end + 1, chunk_size)
        ]

    @staticmethod
    def extract_text(pdf_path: Path | str) -> list[dict]:
        extracted_data = []
        with pymupdf.open(pdf_path) as doc:
            for page_num, page in enumerate(doc, start=1):
                # Extract text structure as a dictionary
                page_dict = page.get_text("dict")
                line_counter = 1

                for block in page_dict.get("blocks", []):
                    # block["type"] == 0 indicates a text block (1 is an image block)
                    if block.get("type") != 0:
                        continue

                    for line in block.get("lines", []):
                        # Combine text from all spans within the line
                        line_text = "".join(
                            span["text"] for span in line.get("spans", [])
                        ).strip()

                        # Skip empty/whitespace-only lines if desired
                        if not line_text:
                            continue

                        # Bounding box coordinates: (x0, y0, x1, y1)
                        bbox = line["bbox"]
                        extracted_data.append(
                            {
                                "pag_number": page_num,
                                "line_number": line_counter,
                                "text": line_text,
                                "bbox": bbox,
                            }
                        )
                        line_counter += 1
        return extracted_data