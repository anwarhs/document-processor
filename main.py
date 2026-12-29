import logging
import os
import sys
from pathlib import Path

from config import load_settings
from helpers.file import file_helper

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(processName)s: %(message)s",
    stream=sys.stdout,
)

APPSETTINGS_PATH = Path(os.environ.get("APPSETTINGS_PATH", "appsettings.json"))


def local_processor(app_settings, root_folder):
    try:
        # logger.info("Processing files in LOCAL mode...")
        input_file = file_helper.join_paths(
            app_settings.local.file_path, app_settings.local.file_name
        )

        # process the file
        from services.file import file_service
        fp = file_service(app_settings, Path(root_folder))
        fp.run(Path(input_file))

        '''
        # Process the file using FileProcessor
        from utils.file_processor import FileProcessor
        file_processor = FileProcessor(app_settings, root_folder)
        file_processor.process_file(input_file)
        '''
    except Exception:
        logger.exception("Error occurred while processing files in LOCAL mode")


def main() -> int:
    try:
        logger.info("Starting application...")
        # Disable Tesseract multithreading
        os.environ["OMP_THREAD_LIMIT"] = "1"
        # load application settings
        app_settings = load_settings(APPSETTINGS_PATH)
        # logger.info(f"Loaded settings: {app_settings.test.mode.name}")
        # TODO: Validate app settings and environment variables
        # Create a temporary directory for processing files
        root_folder = file_helper.join_paths(os.getcwd(), "temp")
        file_helper.create_directory(root_folder)

        if app_settings.test.mode == 1:
            local_processor(app_settings, root_folder)

        logger.info("Application finished successfully.")
    except Exception:
        logger.exception("Fatal error")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
