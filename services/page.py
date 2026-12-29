import pymupdf
import re

from pathlib import Path
from typing import Any
from helpers.file import file_helper
from helpers.image import image_helper
from helpers.ocr import ocr_helper
from helpers.pdf import pdf_helper
from models import page_details, page_result, page_text

class page_service:
    def __init__(self, temp_dir: Path, high_dpi: int = 300, low_dpi: int = 100, tesseract_timeout: int = 120):
        self.temp_dir = temp_dir
        self.high_dpi = high_dpi
        self.low_dpi = low_dpi
        self.timeout = tesseract_timeout
        self.folder = ""
        self.page_num = 0

    def image_name(self, name: str) -> str:
        return file_helper.join_paths(self.folder, f"{name}_{self.page_num}.jpeg")

    def run(self, page_num: int, page: pymupdf.Page) -> page_result:
        self.page_num = page_num                
        final_high_image = self.temp_dir / f"{page_num}_high.jpeg"
        final_low_image = self.temp_dir / f"{page_num}_low.jpeg"    
        orientation, rotate, skew_angle = 0, 0, 0
        try:
            # create page images folder        
            pg_folder = self.temp_dir / str(page_num)
            pg_folder.mkdir(parents=True)
            self.folder = str(pg_folder)
            osd = self._get_page_osd(page)
            if len(osd) > 0:
                orientation = osd["orientation"]
                rotate = osd["rotate"]

            # print(f"Page {page_num} OSD results: orientation={orientation}, rotate={rotate}")
            is_rotated = orientation > 0 and orientation != 180
            # get skew angle of the page
            skew_angle = self._get_page_skew_angle(page, rotate, is_rotated)
            # create final high and low dpi images using page details 
            pg_details = page_details(page_num, orientation, rotate, skew_angle)
            self._create_final_images(page, pg_details, final_high_image, final_low_image)
            return page_result(page_num, final_high_image, final_low_image, True, '')
        except Exception as exc:
            message = f"Error occurred while processing the page {page_num}. Using the original page image for processing.\n Error : str{exc}"
            print(message, flush=True)
            # create original page image in case of failure
            pdf_helper.save_page_to_image(page, final_high_image, self.high_dpi)
            pdf_helper.save_page_to_image(page, final_low_image, self.low_dpi)            
            return page_result(page_num, final_high_image, final_low_image, False, message)
        finally:
            file_helper.delete_directory(self.folder)


    def extract_text(self, page_num: int, image_path: Path | str, 
        timeout: int = 120, is_delete_image: bool = False) -> tuple[page_text, ...]:
        result: list[page_text] = []
        try: 
            ocr_data = ocr_helper.get_data(str(image_path), timeout)
            result = _extract_lines(ocr_data, page_num, 5)
            if is_delete_image:
                file_helper.delete_file(image_path)
        except Exception as exc:
            print(f"Extract Text failed for {image_path}: {exc}", flush=True)
        return tuple(result)


    def extract_text_pdf(self, page_num: int, pdf_path: Path | str, minimum_length: int = 5)-> tuple[page_text, ...]:
        result: list[page_text] = []
        try: 
            pg_lines = pdf_helper.extract_text(pdf_path)
            for line in pg_lines:
                text = line['text']
                text = re.sub(r"[^.a-zA-Z0-9-@:/]", " ", text)
                text = re.sub(r"\s+", " ", text).strip()
                if len(text) <= minimum_length:
                    continue

                result.append(
                    page_text(page_num, line['line_number'], text, line['bbox'])
                )
        except Exception as exc:
            print(f"Extract Text failed for page {page_num}: {exc}", flush=True)
        return tuple(result)
    

    def _create_final_images(self, page: pymupdf.Page, pg_details: page_details, final_high_image: Path, final_low_image: Path):
        high_image = self.image_name("high")
        low_image = self.image_name("low")
        pdf_helper.save_page_to_image(page, high_image, self.high_dpi)
        pdf_helper.save_page_to_image(page, low_image, self.low_dpi)

        if pg_details.is_rotated:
            rotate_high_image = self.image_name("high_rotate")
            rotate_low_image = self.image_name("low_rotate")
            image_helper.rotate_image(high_image, rotate_high_image, pg_details.rotate_angle)
            image_helper.rotate_image(low_image, rotate_low_image, pg_details.rotate_angle)
            high_image = rotate_high_image
            low_image = rotate_low_image

        if pg_details.is_skewed:
            deskew_high_image = self.image_name("high_deskew")
            deskew_low_image = self.image_name("low_deskew")
            image_helper.deskew_image(high_image, deskew_high_image, pg_details.skew_angle)
            image_helper.deskew_image(low_image, deskew_low_image, pg_details.skew_angle)
            high_image = deskew_high_image
            low_image = deskew_low_image

        # create final images in root folder
        file_helper.move_file(high_image, final_high_image)
        file_helper.move_file(low_image, final_low_image)


    def _get_page_osd(self, page: pymupdf.Page) -> dict:
        high_dpi_image = self.image_name("high_dpi")
        pdf_helper.save_page_to_image(page, high_dpi_image, self.high_dpi)
        result = _get_osd(page, high_dpi_image, self.timeout)

        if not result[0]:
            pre_image = self.image_name("pre") 
            image_helper.adjust_brightness_opencv(high_dpi_image, pre_image, -100)
            result = _get_osd(page, pre_image, self.timeout)

        return result[1]
    

    def _get_page_skew_angle(self, page: pymupdf.Page, rotate_angle, is_rotated: bool) -> float:
        zoom_image = self.image_name("zoom")
        try:            
            pdf_helper.create_zoom_image(page, zoom_image, 2.0)
            if is_rotated:
                rotated_image = self.image_name("rotated")
                image_helper.rotate_image(zoom_image, rotated_image, rotate_angle)
                zoom_image = rotated_image

            angle = image_helper.get_skew_angle(zoom_image)
            return angle
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Skew angle detection failed for {zoom_image}: {exc}", flush=True)
            return 0.0
    

def _get_osd(page: pymupdf.Page, img_path: str, timeout: int) -> tuple[bool, dict]:
    osd = {}
    is_osd_success = True
    try:        
        # get page orientation and script detection (OSD) values
        osd = ocr_helper.get_osd(img_path, timeout)
    except (OSError, ValueError, RuntimeError):
        print(f"OSD failed for the image : {img_path}", flush=True)
        is_osd_success = False

    return([is_osd_success, osd])   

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
        text = re.sub(r"[^.a-zA-Z0-9-@:/]", " ", text)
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
            page_text(page_number, line_number, text, f"({left}, {top}, {right}, {bottom})")
        )
    return tuple(result)
