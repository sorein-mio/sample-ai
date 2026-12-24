import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from upload_limits import (
    CSV_FULL_LOAD_MAX_BYTES,
    MAX_CSV_ROWS,
    MAX_DIARIZATION_SECONDS,
    MAX_UPLOAD_BYTES,
    csv_row_limit,
    mp3_duration_seconds,
    reject_if_upload_too_large,
    uploaded_file_size_bytes,
    uploaded_mp3_duration_seconds,
)


class FakeUpload:
    def __init__(self, data, size=None):
        self._buffer = io.BytesIO(data)
        self.size = len(data) if size is None else size

    def read(self, *args, **kwargs):
        return self._buffer.read(*args, **kwargs)

    def seek(self, *args, **kwargs):
        return self._buffer.seek(*args, **kwargs)

    def tell(self):
        return self._buffer.tell()


class TestUploadLimits(unittest.TestCase):
    def test_rejects_uploads_over_hard_cap(self):
        uploaded = FakeUpload(b"x", size=MAX_UPLOAD_BYTES + 1)
        error = reject_if_upload_too_large(uploaded)
        self.assertIsNotNone(error)
        self.assertIn("25MB", error)

    def test_allows_uploads_at_hard_cap(self):
        uploaded = FakeUpload(b"x", size=MAX_UPLOAD_BYTES)
        self.assertIsNone(reject_if_upload_too_large(uploaded))

    def test_csv_full_load_only_for_small_files(self):
        self.assertIsNone(csv_row_limit(CSV_FULL_LOAD_MAX_BYTES))
        self.assertEqual(csv_row_limit(CSV_FULL_LOAD_MAX_BYTES + 1), MAX_CSV_ROWS)

    def test_csv_requested_rows_cannot_exceed_cap(self):
        self.assertEqual(
            csv_row_limit(CSV_FULL_LOAD_MAX_BYTES + 1, requested_rows=1_000_000),
            MAX_CSV_ROWS,
        )

    def test_csv_row_limit_rejects_oversize_files(self):
        with self.assertRaises(ValueError):
            csv_row_limit(MAX_UPLOAD_BYTES + 1)

    def test_size_falls_back_to_stream_length(self):
        uploaded = FakeUpload(b"abcdef")
        del uploaded.size
        self.assertEqual(uploaded_file_size_bytes(uploaded), 6)

    def test_short_mp3_duration_is_detected(self):
        mp3_path = os.path.join(tempfile.gettempdir(), "upload_limit_short.mp3")
        result = os.system(
            "ffmpeg -y -f lavfi -i sine=frequency=1000:duration=2 "
            f"-q:a 9 -acodec libmp3lame {mp3_path} >/dev/null 2>&1"
        )
        if result != 0 or not os.path.exists(mp3_path):
            self.skipTest("ffmpeg is required to generate a sample MP3")

        try:
            duration = mp3_duration_seconds(mp3_path)
            self.assertIsNotNone(duration)
            self.assertGreater(duration, 1.5)
            self.assertLess(duration, 3.0)
            self.assertLessEqual(duration, MAX_DIARIZATION_SECONDS)

            with open(mp3_path, "rb") as handle:
                uploaded = FakeUpload(handle.read())
            uploaded.seek(0)
            uploaded_duration = uploaded_mp3_duration_seconds(uploaded)
            self.assertAlmostEqual(uploaded_duration, duration, places=1)
            self.assertEqual(uploaded.tell(), 0)
        finally:
            if os.path.exists(mp3_path):
                os.remove(mp3_path)

    def test_invalid_mp3_duration_fails_closed(self):
        self.assertIsNone(mp3_duration_seconds(io.BytesIO(b"not-an-mp3")))


class TestCsvLoaderGuards(unittest.TestCase):
    def test_load_csv_samples_large_files_even_without_nrows(self):
        import pandas as pd

        rows = ["col"] + [str(i) for i in range(MAX_CSV_ROWS + 50)]
        payload = ("\n".join(rows) + "\n").encode("utf-8")
        uploaded = FakeUpload(payload, size=CSV_FULL_LOAD_MAX_BYTES + 1)

        from csv_analyzer import load_csv

        df, error = load_csv(uploaded)

        self.assertIsNone(error)
        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), MAX_CSV_ROWS)

    def test_load_csv_rejects_oversize_file(self):
        uploaded = FakeUpload(b"col\n1\n", size=MAX_UPLOAD_BYTES + 1)
        from csv_analyzer import load_csv

        df, error = load_csv(uploaded)

        self.assertIsNone(df)
        self.assertIn("25MB", error)


if __name__ == "__main__":
    unittest.main()
