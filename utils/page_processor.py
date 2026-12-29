import re
from typing import Any

import pymupdf

from helpers.file import file_helper
from helpers.image import image_helper
from helpers.ocr import ocr_helper
from helpers.pdf import pdf_helper
from models import ocr_settings, page_details, page_summary, page_text


class PageProcessor:
    def __init__(self, temp_dir: str, ocr_settings: ocr_settings):
        self.temp_dir = temp_dir
        self.ocr_settings = ocr_settings
        self.folder = ""
        self.page_num = 0

    def image_name(self, name: str) -> str:
        return file_helper.join_paths(self.folder, f"{name}_{self.page_num}.jpeg")

    def pdf_name(self, parent_folder: str) -> str:
        return file_helper.join_paths(parent_folder, f"{self.page_num}.pdf")

    def process(self, page_num: int, page: pymupdf.Page) -> page_summary:
        self.folder = file_helper.join_paths(self.temp_dir, f"{page_num}")
        self.page_num = page_num
        try:            
            orientation, rotate, skew_angle = 0, 0, 0
            # create page images
            file_helper.create_directory(self.folder)
            # print(f"Processing page {page_num}")
            input_dpi_image = self.image_name("input_dpi")
            pre_image = self.image_name("pre")
            pdf_helper.save_page_to_image(
                page, input_dpi_image, dpi=self.ocr_settings.input_dpi
            )
            image_helper.adjust_brightness_opencv(input_dpi_image, pre_image, -100)
            # get page orientation and script detection (OSD) value
            osd = _get_page_osd(
                input_dpi_image, pre_image, self.ocr_settings.timeout_seconds
            )
            orientation = osd["orientation"]
            rotate = osd["rotate"]
            # print(f"Page {page_num} OSD results: orientation={orientation}, rotate={rotate}")
            isRotated = orientation > 0 and orientation != 180
            # get skew angle of the page
            zoom_image = self.image_name("zoom")
            pdf_helper.create_zoom_image(page, zoom_image, 2.0)
            if isRotated:
                rotated_image = self.image_name("rotated")
                image_helper.rotate_image(zoom_image, rotated_image, rotate)
                zoom_image = rotated_image

            skew_angle = _get_page_skew_angle(zoom_image)
            pg_details = page_details(
                page_num, orientation, rotate, skew_angle
            )
            ocr_pdf = self._perform_ocr(pg_details, page)
            # get page text
            pg_text = self._extract_text(input_dpi_image, pg_details)
            return page_summary(
                page_num, ocr_pdf, pg_text, pg_details.is_success, pg_details.error_message
            )
        finally:
            file_helper.delete_directory(self.folder)

    def _perform_ocr(self, pg_details: page_details, page: pymupdf.Page) -> str:
        pg_number = pg_details.page_number
        out_dpi = self.ocr_settings.output_dpi
        parent_dir = file_helper.get_parent_directory(self.folder)
        destination_pdf = file_helper.join_paths(parent_dir, f"{pg_number}.pdf")
        # create final image for OCR
        final_image = self.image_name("final")
        pdf_helper.save_page_to_image(page, final_image, out_dpi)

        try:
            if not pg_details.is_success:
                print(
                    f"Page {pg_number} processed with errors. Orientation: {pg_details.orientation}, Rotate: {pg_details.rotate_angle}, Skew: {pg_details.skew_angle}, Error: {pg_details.error_message}",
                    flush=True,
                )

            if pg_details.is_rotated:
                rotated_image = self.image_name("rotated")
                image_helper.rotate_image(
                    final_image, rotated_image, pg_details.rotate_angle
                )
                final_image = rotated_image

            if pg_details.is_skewed:
                deskew_image = self.image_name("deskew")
                image_helper.deskew_image(
                    final_image, deskew_image, pg_details.skew_angle
                )
                final_image = deskew_image

            # perform ocr
            ocr_helper.ocr_pdf(
                final_image, destination_pdf, dpi=out_dpi, language="eng", timeout=300
            )
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Failed to create ocr pdf for page {pg_number}: {exc}", flush=True)
            # do ocr using original image
            ocr_helper.ocr_pdf(
                final_image, destination_pdf, dpi=out_dpi, language="eng", timeout=300
            )
        return destination_pdf

    def _extract_text(
        self, image_path: str, pg_details: page_details
    ) -> tuple[page_text, ...]:
        result: list[page_text] = []
        try:
            final_image = image_path
            if pg_details.is_rotated:
                rotated_image = self.image_name("rotated")
                image_helper.rotate_image(
                    final_image, rotated_image, pg_details.rotate_angle
                )
                final_image = rotated_image

            if pg_details.is_skewed:
                deskew_image = self.image_name("deskew")
                image_helper.deskew_image(
                    final_image, deskew_image, pg_details.skew_angle
                )
                final_image = deskew_image

            ocr_data = ocr_helper.get_data(
                final_image, self.ocr_settings.timeout_seconds
            )
            result = _extract_lines(ocr_data, self.page_num, 5)
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Extract Text failed for {image_path}: {exc}", flush=True)
        return tuple(result)


def _get_page_osd(input_image: str, pre_image: str, timeout: int) -> dict:
    osd = {}
    is_osd_success = True
    try:
        # get page orientation and script detection (OSD) values
        osd = ocr_helper.get_osd(input_image, timeout)
    except (OSError, ValueError, RuntimeError):
        print(f"OSD failed, lowering brightness for OCR. {input_image}", flush=True)
        is_osd_success = False

    if not is_osd_success:
        try:
            osd = ocr_helper.get_osd(pre_image, timeout)
        except (OSError, ValueError, RuntimeError):
            print(
                f"OSD failed even after adjusting brightness. {pre_image}", flush=True
            )
    return osd


def _get_page_skew_angle(image_path: str) -> float:
    try:
        angle = image_helper.get_skew_angle(image_path)
        return angle
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Skew angle detection failed for {image_path}: {exc}", flush=True)
        return 0.0


def _extract_lines(
    data: dict[str, list[Any]], page_number: int, minimum_length: int
) -> tuple[page_text, ...]:
    grouped: dict[tuple[int, int, int], list[int]] = {}
    count = len(data.get("text", []))
    for index in range(count):
        text = str(data["text"][index]).strip()
        if text:
            key = (
                int(data["block_num"][index]),
                int(data["par_num"][index]),
                int(data["line_num"][index]),
            )
            grouped.setdefault(key, []).append(index)

    result: list[page_text] = []
    for line_number, indices in enumerate(grouped.values(), 1):
        text = " ".join(str(data["text"][index]).strip() for index in indices)
        text = re.sub(r"[^.a-zA-Z0-9-:/]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= minimum_length:
            continue
        left = min(int(data["left"][index]) for index in indices)
        top = min(int(data["top"][index]) for index in indices)
        right = max(
            int(data["left"][index]) + int(data["width"][index]) for index in indices
        )
        bottom = max(
            int(data["top"][index]) + int(data["height"][index]) for index in indices
        )
        result.append(
            page_text(
                page_number, line_number, text, f"({left}, {top}, {right}, {bottom})"
            )
        )
    return tuple(result)
