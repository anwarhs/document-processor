import os
import shutil
from pathlib import Path


class file_helper:
    @staticmethod
    def is_file(path: str) -> bool:
        return os.path.isfile(path)

    @staticmethod
    def is_directory(path: str) -> bool:
        return os.path.isdir(path)

    @staticmethod
    def get_file_extension(path: str) -> str:
        return os.path.splitext(path)[1].lower()

    @staticmethod
    def get_file_name(path: str) -> str:
        return os.path.basename(path)

    @staticmethod
    def get_file_name_without_extension(path: str) -> str:
        return os.path.splitext(os.path.basename(path))[0]

    @staticmethod
    def get_file_size(path: str) -> int:
        return os.path.getsize(path)

    @staticmethod
    def join_paths(*paths: str) -> str:
        return os.path.join(*paths)

    @staticmethod
    def create_directory(path: str) -> None:
        os.makedirs(path, exist_ok=True)

    @staticmethod
    def delete_directory(path: Path | str) -> None:
        try:
            shutil.rmtree(path, ignore_errors=True)
        except OSError as exc:
            print(f"Failed to delete directory {path}: {exc}", flush=True)

    @staticmethod
    def get_parent_directory(path: str) -> str:
        return os.path.dirname(path.strip("/").strip("\\"))

    @staticmethod
    def move_file(src: Path | str, dst: Path | str) -> None:
        shutil.move(src, dst)

    @staticmethod
    def copy_file(src: str, dst: str) -> None:
        shutil.copy2(src, dst)

    @staticmethod
    def delete_file(path:str) -> None:
        if os.path.exists(path):
            os.remove(path)