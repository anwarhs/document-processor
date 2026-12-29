import ocrmypdf
import pytesseract
from pathlib import Path
from pytesseract import Output


class ocr_helper:
    @staticmethod
    def get_data(image_path: str, timeout_seconds: int = 120) -> dict:
        data = pytesseract.image_to_data(
            image_path,
            output_type=Output.DICT,
            config="osd --psm 3",
            timeout=timeout_seconds,
        )
        return data

    @staticmethod
    def get_osd(image_path: str, timeout_seconds: int = 120) -> dict:
        osd = pytesseract.image_to_osd(
            image_path,
            output_type=Output.DICT,
            config="osd --psm 1",
            timeout=timeout_seconds,
        )
        return osd

    @staticmethod
    def get_rotation_angle(image_path: str, timeout_seconds: int = 120) -> float:
        try:
            osd = ocr_helper.get_osd(image_path, timeout_seconds)
            confidence = float(osd.get("orientation_conf", 0))
            return int(osd.get("rotate", 0)) % 360 if confidence >= 1.0 else 0
            # rotation_angle = osd.get('rotate', 0)
            # return float(rotation_angle)
        except (pytesseract.TesseractError, RuntimeError):
            print(f"OSD failed for image_path -> {image_path}", flush=True)
            return 0

    @staticmethod
    def ocr_pdf(
        image_path: Path | str,
        output_pdf: Path | str,
        dpi: int = 100,
        language: str = "eng",
        timeout: int = 300,
    ) -> None:
        # Suppresses informational and warning messages
        ocrmypdf.configure_logging(ocrmypdf.Verbosity.quiet)
        ocrmypdf.ocr(
            image_path,
            output_pdf,
            image_dpi=dpi,
            output_type="pdf",
            language=language,
            timeout=timeout,
            optimize=2,
            jbig2_lossy=True,
            force_ocr=True,
            keep_temporary_files=False,
            use_threads=False,
            rotate_pages=False,
            deskew=False,
            progress_bar=False,
        )
