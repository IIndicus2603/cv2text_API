import asyncio
import glob
import logging
import os
import time
from abc import ABC, abstractmethod

from docx import Document
import pdfplumber

from models import CVResult, CVStatus


logger = logging.getLogger(__name__)

# Lớp cơ sở cho tất cả extractor
class BaseExtractor(ABC):
    @abstractmethod
    def extract(self, file_path: str) -> str: ...

    # Chạy extract() trong luồng riêng để không chặn event loop
    async def extract_async(self, file_path: str) -> str:
        result = await asyncio.to_thread(self.extract, file_path)
        return result


# Trích xuất văn bản từ file PDF bằng pdfplumber
class PdfExtractor(BaseExtractor):
    def extract(self, file_path: str) -> str:
        parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    parts.append(page_text)
        return "\n".join(parts).strip()


# Trích xuất văn bản từ file .docx bằng python-docx
class DocxExtractor(BaseExtractor):
    def extract(self, file_path: str) -> str:
        doc = Document(file_path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()


# Chuyển file với extractor tương ứng
EXTRACTOR_MAP: dict[str, BaseExtractor] = {
    ".pdf": PdfExtractor(),
    ".docx": DocxExtractor(),
}

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(EXTRACTOR_MAP)


# Service chính: quét thư mục và trích xuất văn bản từ tất cả file CV
class CVExtractorService:
    def __init__(self):
        self._extractors = EXTRACTOR_MAP

    # Tìm tất cả file trong thư mục
    def _scan_files(self, folder_path: str) -> list[str]:
        # Sử dụng glob để tìm tất cả file trong thư mục và subfolder
        pattern = os.path.join(folder_path, "**", "*")
        all_files = [f for f in glob.glob(pattern, recursive=True) if os.path.isfile(f)]

        # Lọc ra các file không được hỗ trợ
        supported, skipped = [], []
        for f in all_files:
            if os.path.splitext(f)[1].lower() in SUPPORTED_EXTENSIONS:
                supported.append(f)
            else:
                skipped.append(f)

        if skipped:
            logger.warning("Skipped %d unsupported file(s): %s", len(skipped), [os.path.basename(f) for f in skipped])

        logger.info("Found %d supported file(s) to process", len(supported))
        return sorted(supported)

    # Xử lý một file đơn
    def _process_single_file(self, file, ext) -> CVResult:
        common = dict(
            file_name=file.filename,
            extension=ext,
        )
        fname = common["file_name"]
        try:
            # Trích xuất văn bản bằng extractor tương ứng
            t0 = time.perf_counter()
            text = self._extractors[ext].extract(file.file)
            elapsed = time.perf_counter() - t0

            if not text.strip():
                logger.warning("No text content extracted from '%s'", fname)
                return CVResult(**common, status=CVStatus.ERROR, error_message="No text content extracted (file may be empty or image-only)")
            
            logger.info("Extracted '%s' in %.2fs (%d chars)", fname, elapsed, len(text))
            return CVResult(**common, status=CVStatus.SUCCESS, text=text)

        except Exception as exc:
            logger.error("Failed to extract '%s': %s", fname, exc)
            return CVResult(**common, status=CVStatus.ERROR, error_message=str(exc))

    # xử lý từng file trong thư mục
    async def _process_file(self, file_path: str) -> CVResult:
        ext = os.path.splitext(file_path)[1].lower()
        common = dict(
            file_name=os.path.basename(file_path),
            extension=ext,
        )
        fname = common["file_name"]
        try:
            # Trích xuất văn bản bằng extractor tương ứng
            t0 = time.perf_counter()
            text = await self._extractors[ext].extract_async(file_path)
            elapsed = time.perf_counter() - t0

            if not text.strip():
                logger.warning("No text content extracted from '%s'", fname)
                return CVResult(**common, status=CVStatus.ERROR, error_message="No text content extracted (file may be empty or image-only)")

            logger.debug("Extracted '%s' in %.2fs (%d chars)", fname, elapsed, len(text))
            return CVResult(**common, status=CVStatus.SUCCESS, text=text)

        except Exception as exc:
            logger.error("Failed to extract '%s': %s", fname, exc)
            return CVResult(**common, status=CVStatus.ERROR, error_message=str(exc))

    # Xử lý tất cả file đồng thời và trả về kết quả
    async def extract_all(self, folder_path: str) -> list[CVResult]:
        # Quét thư mục để tìm tất cả file cần xử lý
        files = self._scan_files(folder_path)
        if not files:
            return []

        # Chạy extract_async() cho tất cả file đồng thời
        logger.info("Starting extraction of %d file(s) from '%s'", len(files), folder_path)
        tasks = [self._process_file(fp) for fp in files]
        t0 = time.perf_counter()
        results = list(await asyncio.gather(*tasks))
        elapsed = time.perf_counter() - t0

        # Trả về kết quả
        success = sum(1 for r in results if r.status == CVStatus.SUCCESS)
        failed = len(results) - success
        if failed:
            logger.warning("Extraction complete: %d/%d succeeded, %d failed (%.2fs)", success, len(results), failed, elapsed)
        else:
            logger.info("Extraction complete: %d/%d succeeded (%.2fs)", success, len(results), elapsed)
        return results