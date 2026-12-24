"""アップロードと重い処理の上限。Streamlit プロセスを使い切られないようにする。"""

import os

# Community Cloud のメモリ上限に収まるよう、アップロード自体を制限する。
# Whisper の transcription API も 25MB が上限。
MAX_UPLOAD_MB = 25
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

# これを超える CSV は全件読み込みせず、先頭行だけを読む。
CSV_FULL_LOAD_MAX_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 10_000

MAX_AUDIO_BYTES = MAX_UPLOAD_BYTES

# 話者分離は長さに比例して CPU とメモリを使う。ビットレートに依存しない上限。
MAX_DIARIZATION_SECONDS = 10 * 60


def uploaded_file_size_bytes(uploaded_file):
    """アップロード済みファイルのバイト数を返す。"""
    size = getattr(uploaded_file, "size", None)
    if isinstance(size, int) and size >= 0:
        return size

    current = uploaded_file.tell()
    uploaded_file.seek(0, os.SEEK_END)
    size = uploaded_file.tell()
    uploaded_file.seek(current)
    return size


def reject_if_upload_too_large(uploaded_file, max_bytes=MAX_UPLOAD_BYTES):
    """上限超過ならエラーメッセージ、問題なければ None。"""
    size = uploaded_file_size_bytes(uploaded_file)
    if size > max_bytes:
        max_mb = max_bytes / (1024 * 1024)
        return f"ファイルサイズが上限（{max_mb:.0f}MB）を超えています。"
    return None


def csv_row_limit(file_size_bytes, requested_rows=None):
    """pandas に渡す nrows。小さいファイルの全件読み込みだけ None を返す。"""
    if file_size_bytes > MAX_UPLOAD_BYTES:
        raise ValueError("upload exceeds maximum size")

    if requested_rows is not None:
        requested_rows = max(1, min(int(requested_rows), MAX_CSV_ROWS))

    if file_size_bytes > CSV_FULL_LOAD_MAX_BYTES:
        return MAX_CSV_ROWS if requested_rows is None else requested_rows
    return requested_rows


def mp3_duration_seconds(source):
    """MP3 の長さ（秒）。判定できない場合は None。"""
    from mutagen.mp3 import MP3

    try:
        audio = MP3(source)
        length = float(audio.info.length)
    except Exception:
        return None
    if length <= 0:
        return None
    return length


def uploaded_mp3_duration_seconds(uploaded_file):
    """アップロード済み MP3 の長さ（秒）。読み取り後にポインタを先頭へ戻す。"""
    uploaded_file.seek(0)
    try:
        return mp3_duration_seconds(uploaded_file)
    finally:
        uploaded_file.seek(0)
