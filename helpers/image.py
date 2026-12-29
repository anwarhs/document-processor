import cv2
import imutils
import numpy as np
from pathlib import Path
from PIL import Image, ImageColor, ImageEnhance


class image_helper:
    @staticmethod
    def adjust_brightness(
        in_file: Path | str, out_file: Path | str, brightness_factor: float = 1.5
    ) -> None:
        with Image.open(in_file) as img:
            enhancer = ImageEnhance.Brightness(img)
            enhanced_img = enhancer.enhance(brightness_factor)
            enhanced_img.save(out_file)

    @staticmethod
    def adjust_contrast(
        in_file: Path | str, out_file: Path | str, contrast_factor: float = 1.5
    ) -> None:
        with Image.open(in_file) as img:
            enhancer = ImageEnhance.Contrast(img)
            enhanced_img = enhancer.enhance(contrast_factor)
            enhanced_img.save(out_file)

    @staticmethod
    def adjust_brightness_opencv(in_file: Path | str, out_file: Path | str, value=50) -> None:
        img = cv2.imread(in_file, cv2.IMREAD_COLOR)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, s, v = cv2.split(hsv)
        v = cv2.add(v, value)
        v[v > 255] = 255
        v[v < 0] = 0
        final_hsv = cv2.merge((h, s, v))
        img = cv2.cvtColor(final_hsv, cv2.COLOR_HSV2BGR)
        # save the image
        cv2.imwrite(out_file, img)
        return img

    @staticmethod
    def get_skew_angle(image_path: Path | str) -> float:
        with Image.open(image_path) as img:
            gray = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2GRAY)
            if max(gray.shape) > 2500:
                scale = 2500 / max(gray.shape)
                gray = cv2.resize(
                    gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
                )
            foreground = cv2.threshold(
                gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU
            )[1]
            coordinates = np.column_stack(np.where(foreground > 0))
            if len(coordinates) < 100:
                return 0.0
            angle = cv2.minAreaRect(coordinates[:, ::-1].astype(np.float32))[-1]
            angle = -(90 + angle) if angle > 45 else -angle
            return float(angle) if abs(angle) <= 15 else 0.0

    @staticmethod
    def rotate_image(in_file: Path | str, out_file: Path | str, angle: float) -> None:
        # convert file path to CV2 image
        image = cv2.imread(in_file, cv2.IMREAD_COLOR)
        cv2Image = cv2.cvtColor(image, cv2.IMREAD_COLOR)
        # rotate the image
        rotated = imutils.rotate_bound(cv2Image, angle=angle)
        # save the image
        cv2.imwrite(out_file, rotated)

    @staticmethod
    def deskew_image(in_file: Path | str, out_file: Path | str, angle: float) -> None:
        with Image.open(in_file) as im:
            # According to Pillow docs, .rotate() will automatically use Image.NEAREST
            # resampling if image is mode '1' or 'P'
            deskewed = im.rotate(
                angle,
                resample=Image.Resampling.BICUBIC,
                fillcolor=ImageColor.getcolor("white", mode=im.mode),  # type: ignore
            )
            deskewed.save(out_file)
