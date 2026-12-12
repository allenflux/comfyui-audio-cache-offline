import os
import time
import hashlib
import mimetypes
import subprocess
import shutil
from urllib.parse import urlparse, unquote

import requests
import torch
import folder_paths

from .safe_fetch import UnsafeURLError, assert_safe_url, assert_static_url, safe_get
from .safe_proxy import YTDLP_PROTOCOL_FILTER, run_ytdlp

# --- Try to import torchaudio (ComfyUI standard for AUDIO loading) ---
try:
    import torchaudio
except ImportError:
    print("Warning: comfyui-audio-cache: torchaudio not found. Audio loading will fail until installed.")
    torchaudio = None


def _resolve_local_audio_path(path):
    real_path = os.path.realpath(path)
    input_dir = os.path.realpath(folder_paths.get_input_directory())
    try:
        inside_input = os.path.commonpath([input_dir, real_path]) == input_dir
    except ValueError:
        raise UnsafeURLError() from None
    if not inside_input or real_path == input_dir or not os.path.isfile(real_path):
        raise UnsafeURLError()
    return real_path


# --- Helper: Get Filename and Extension from URL ---
def get_audio_filename_and_extension(url, response_headers=None):
    url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()

    _, ext_from_path = os.path.splitext(unquote(urlparse(url).path.split('/')[-1]))
    ext_from_path = ext_from_path.lower()

    content_type_ext = None
    if response_headers:
        content_type = response_headers.get('Content-Type', '').split(';')[0].strip().lower()
        audio_mime_map = {
            'audio/mpeg': '.mp3',
            'audio/mp3': '.mp3',
            'audio/mpeg3': '.mp3',
            'audio/wav': '.wav',
            'audio/wave': '.wav',
            'audio/x-wav': '.wav',
            'audio/vnd.wave': '.wav',
            'audio/mp4': '.m4a',
            'audio/x-m4a': '.m4a',
            'audio/aac': '.aac',
            'audio/x-aac': '.aac',
            'audio/ogg': '.ogg',
            'audio/opus': '.opus',
            'audio/flac': '.flac',
            'audio/x-flac': '.flac',
            'audio/webm': '.webm',
        }
        for mime_key, mapped_ext in audio_mime_map.items():
            if mime_key in content_type:
                content_type_ext = mapped_ext
                break
        if not content_type_ext and content_type.startswith('audio/'):
            guessed_ext = mimetypes.guess_extension(content_type)
            if guessed_ext:
                content_type_ext = guessed_ext.lower()

    mimetype_ext = None
    mimetype_url_guess = mimetypes.guess_type(url)[0]
    if mimetype_url_guess and mimetype_url_guess.startswith('audio/'):
        guessed_ext = mimetypes.guess_extension(mimetype_url_guess)
        if guessed_ext:
            mimetype_ext = guessed_ext.lower()

    common_audio_exts = {'.mp3', '.wav', '.m4a', '.flac', '.ogg', '.opus', '.aac', '.webm', '.wma'}

    if content_type_ext:
        final_ext = content_type_ext
    elif ext_from_path in common_audio_exts:
        final_ext = ext_from_path
    elif mimetype_ext:
        final_ext = mimetype_ext
    elif ext_from_path and ext_from_path.startswith('.') and len(ext_from_path) > 1:
        final_ext = ext_from_path
    else:
        final_ext = ".dat"

    if not final_ext.startswith('.'):
        final_ext = '.' + final_ext

    return url_hash, final_ext


class LoadAudioFromURLCached:
    AUDIO_SUBDIR = "audio"
    CATEGORY = "MediaLoaders"
    MAX_AUDIO_SIZE_MB = 100
    MAX_AUDIO_SIZE_BYTES = MAX_AUDIO_SIZE_MB * 1024 * 1024
    COMMON_AUDIO_EXTS = ['.mp3', '.wav', '.m4a', '.flac', '.ogg', '.opus', '.aac', '.webm', '.wma']

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "url": ("STRING", {"multiline": False, "default": ""}),
                "filename_prefix": ("STRING", {"multiline": False, "default": "aud"}),
                "force_format": ("STRING", {"multiline": False, "default": "mp3"}),
            }
        }

    RETURN_TYPES = ("AUDIO", "FLOAT")
    RETURN_NAMES = ("audio", "duration")
    FUNCTION = "load_audio"

    # ---- Cache / path helpers ----
    @staticmethod
    def _is_m3u8_url(url, response_headers=None):
        if os.path.splitext(unquote(urlparse(url).path))[1].lower() in (".m3u8", ".m3u"):
            return True
        if response_headers:
            content_type = response_headers.get('Content-Type', '').lower()
            if any(ct in content_type for ct in (
                'application/vnd.apple.mpegurl',
                'application/x-mpegurl',
                'audio/mpegurl',
                'audio/x-mpegurl',
            )):
                return True
        return False

    def _determine_final_path(self, url, filename_prefix, force_format="mp3",
                              response_headers=None, is_m3u8=False, create_dir=True):
        base_input_dir = folder_paths.get_input_directory()
        cache_dir = os.path.join(base_input_dir, self.AUDIO_SUBDIR)
        if create_dir:
            os.makedirs(cache_dir, exist_ok=True)

        url_hash = hashlib.md5(url.encode('utf-8')).hexdigest()

        if is_m3u8:
            ext = f".{force_format.lower().lstrip('.')}"
        else:
            _, ext_from_url = get_audio_filename_and_extension(url, response_headers)
            if ext_from_url == ".dat" or not ext_from_url.startswith('.'):
                ext = f".{force_format.lower().lstrip('.')}"
            else:
                ext = ext_from_url

        filename_on_disk = f"{filename_prefix}_{url_hash}{ext}"
        return os.path.join(cache_dir, filename_on_disk), cache_dir, url_hash, filename_prefix

    def _check_cache(self, cache_dir, filename_prefix, url_hash,
                     force_format="mp3", is_m3u8_source=False):
        if is_m3u8_source:
            target_exts = [f".{force_format.lower().lstrip('.')}"]
        else:
            target_exts = sorted(set(self.COMMON_AUDIO_EXTS + [f".{force_format.lower().lstrip('.')}"]))

        for ext_check in target_exts:
            path_to_check = os.path.join(cache_dir, f"{filename_prefix}_{url_hash}{ext_check}")
            if not os.path.exists(path_to_check):
                continue

            file_size = os.path.getsize(path_to_check)
            if file_size == 0:
                try:
                    os.remove(path_to_check)
                except OSError:
                    pass
                continue
            if file_size > self.MAX_AUDIO_SIZE_BYTES:
                size_mb = file_size / (1024 * 1024)
                print(f"[Audio Cache] Cached file {path_to_check} ({size_mb:.2f}MB) exceeds "
                      f"limit of {self.MAX_AUDIO_SIZE_MB}MB. Removing.")
                try:
                    os.remove(path_to_check)
                except OSError as e_rem:
                    print(f"[Audio Cache] Warning: Could not remove oversized file: {e_rem}")
                continue
            return path_to_check
        return None

    @classmethod
    def IS_CHANGED(cls, url, filename_prefix="aud", force_format="mp3"):
        url = (url or "").strip()
        if not url:
            return float("nan")
        # Local absolute path: key on mtime/size so same-name replacements are detected.
        if os.path.isabs(url):
            local_path = _resolve_local_audio_path(url)
            stat_info = os.stat(local_path)
            return f"local-{stat_info.st_mtime}-{stat_info.st_size}-{local_path}"

        assert_static_url(url)
        instance = cls()
        is_m3u8_guess = instance._is_m3u8_url(url)

        _, cache_dir, url_hash, actual_prefix = instance._determine_final_path(
            url, filename_prefix, force_format,
            response_headers=None, is_m3u8=is_m3u8_guess, create_dir=False,
        )
        cached_file = instance._check_cache(
            cache_dir, actual_prefix, url_hash, force_format, is_m3u8_source=is_m3u8_guess,
        )

        if cached_file:
            stat_info = os.stat(cached_file)
            return f"{stat_info.st_mtime}-{stat_info.st_size}-{url}-{filename_prefix}-{force_format}"
        return f"nocache-{time.time()}-{url}-{filename_prefix}-{force_format}"

    # ---- Audio loading ----
    def _torchaudio_load(self, audio_path):
        """Try torchaudio with multiple backends to dodge the torchcodec requirement."""
        if torchaudio is None:
            raise RuntimeError(
                "缺少 Python 包 torchaudio。请在 ComfyUI 的 Python 环境中安装与 torch 版本匹配的 torchaudio 离线 wheel。"
            )

        last_err = None
        # Try explicit backends first (soundfile covers wav/flac/ogg without torchcodec).
        for backend in ("soundfile", "sox", "ffmpeg", None):
            try:
                if backend is None:
                    return torchaudio.load(audio_path)
                return torchaudio.load(audio_path, backend=backend)
            except TypeError:
                # Older torchaudio versions don't accept `backend=` kwarg.
                try:
                    return torchaudio.load(audio_path)
                except Exception as e_legacy:
                    last_err = e_legacy
                    break
            except Exception as e:
                last_err = e
                continue
        raise last_err if last_err else RuntimeError("torchaudio.load failed with all backends")

    def _soundfile_load(self, audio_path):
        """Fallback: read via the soundfile library directly."""
        try:
            import soundfile as sf
        except ImportError as exc:
            raise RuntimeError(
                "缺少 Python 包 soundfile。请在 ComfyUI 的 Python 环境中安装 soundfile 离线 wheel。"
            ) from exc
        try:
            import numpy as np
            data, sample_rate = sf.read(audio_path, always_2d=True)  # (N, C)
            waveform = torch.from_numpy(data.astype(np.float32).T).contiguous()  # (C, N)
            return waveform, int(sample_rate)
        except Exception as e:
            print(f"soundfile failed to load {audio_path}: {e}")
            return None

    def _load_audio_tensor(self, audio_path):
        """Load an audio file into ComfyUI AUDIO dict + duration (seconds)."""
        waveform = None
        sample_rate = None
        errors = []

        # 1. torchaudio with explicit backends
        try:
            waveform, sample_rate = self._torchaudio_load(audio_path)
        except Exception as e_ta:
            errors.append(f"torchaudio: {e_ta}")
            print(f"torchaudio failed to load {audio_path}: {e_ta}. Trying soundfile.")

        # 2. soundfile direct
        if waveform is None:
            try:
                sf_result = self._soundfile_load(audio_path)
                if sf_result is not None:
                    waveform, sample_rate = sf_result
            except RuntimeError as exc:
                errors.append(f"soundfile: {exc}")

        # 3. ffmpeg → WAV → retry
        if waveform is None:
            try:
                converted = self._ffmpeg_convert_to_wav(audio_path)
            except FileNotFoundError as exc:
                errors.append(f"ffmpeg: {exc}")
                converted = None
            if converted is not None:
                try:
                    waveform, sample_rate = self._torchaudio_load(converted)
                except Exception as e_conv:
                    errors.append(f"torchaudio(converted): {e_conv}")
                    try:
                        sf_result = self._soundfile_load(converted)
                        if sf_result is not None:
                            waveform, sample_rate = sf_result
                    except RuntimeError as exc:
                        errors.append(f"soundfile(converted): {exc}")

        if waveform is None or sample_rate is None:
            raise RuntimeError(
                f"Failed to load audio {audio_path}. Tried: {' | '.join(errors) or 'no backends available'}"
            )

        # ComfyUI AUDIO format: {"waveform": (B, C, N), "sample_rate": int}
        if waveform.dim() == 1:
            waveform = waveform.unsqueeze(0)  # (C=1, N)
        if waveform.dim() == 2:
            waveform = waveform.unsqueeze(0)  # add batch dim -> (1, C, N)

        num_samples = waveform.shape[-1]
        duration = float(num_samples) / float(sample_rate) if sample_rate > 0 else 0.0

        audio = {"waveform": waveform, "sample_rate": int(sample_rate)}
        return audio, duration

    def _ffmpeg_convert_to_wav(self, src_path):
        """Fallback: use ffmpeg to transcode the file to WAV so torchaudio can read it."""
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise FileNotFoundError(
                "可选转码依赖 ffmpeg 缺失。请把 ffmpeg 可执行文件所在目录加入 ComfyUI 进程的 PATH。"
            )
        dst_path = src_path + ".converted.wav"
        try:
            subprocess.run(
                [ffmpeg, "-y", "-i", src_path, "-vn", "-ac", "2", "-ar", "44100", dst_path],
                capture_output=True, text=True, timeout=180, check=True,
            )
            if os.path.exists(dst_path) and os.path.getsize(dst_path) > 0:
                return dst_path
        except Exception as e:
            print(f"ffmpeg conversion failed for {src_path}: {e}")
        return None

    # ---- Downloaders ----
    def _download_with_yt_dlp(self, url, output_path, force_format):
        assert_safe_url(url)
        if shutil.which("yt-dlp") is None:
            raise RuntimeError(
                "url 指向流媒体或 m3u8 播放列表，缺少 yt-dlp。"
                "请把 yt-dlp 可执行文件所在目录加入 ComfyUI 进程的 PATH，"
                "或在断网环境将 url 填为已下载音频在 ComfyUI 输入目录中的绝对路径。"
            )

        temp_output_path = f"{output_path}.{os.getpid()}.{time.time()}.tmp"
        clean_format = force_format.lower().lstrip('.')

        command = [
            "yt-dlp", "--ignore-config", "--no-playlist",
            "-o", temp_output_path,
            "-f", f"bestaudio{YTDLP_PROTOCOL_FILTER}/best{YTDLP_PROTOCOL_FILTER}",
            "--extract-audio",
            "--audio-format", clean_format,
            "--quiet",
            "--no-warnings",
            "--max-filesize", f"{self.MAX_AUDIO_SIZE_MB}M",
            "--", url,
        ]

        if os.path.exists(output_path):
            print(f"Final destination {output_path} already exists. Skipping yt-dlp download.")
            return True

        print(f"Executing yt-dlp to temporary file: {temp_output_path}")

        # yt-dlp may append a new extension after --extract-audio; locate actual file.
        produced_path = None
        try:
            process = run_ytdlp(command, check=True, timeout=300)

            candidate_paths = [temp_output_path, f"{temp_output_path}.{clean_format}"]
            temp_dir = os.path.dirname(temp_output_path)
            temp_base = os.path.basename(temp_output_path)
            if os.path.isdir(temp_dir):
                for name in os.listdir(temp_dir):
                    if name.startswith(temp_base):
                        candidate_paths.append(os.path.join(temp_dir, name))

            for p in candidate_paths:
                if os.path.exists(p) and os.path.getsize(p) > 0:
                    produced_path = p
                    break

            if produced_path is None:
                yt_stderr = process.stderr or ""
                if "max filesize" in yt_stderr.lower() or "file_size_limit_exceeded" in yt_stderr.lower():
                    raise RuntimeError(
                        f"yt-dlp aborted download for {url} due to max filesize limit "
                        f"({self.MAX_AUDIO_SIZE_MB}MB)."
                    )
                raise RuntimeError("yt-dlp produced no audio file.")

            size_on_disk = os.path.getsize(produced_path)
            if size_on_disk > self.MAX_AUDIO_SIZE_BYTES:
                size_mb = size_on_disk / (1024 * 1024)
                raise RuntimeError(
                    f"Audio downloaded by yt-dlp ({size_mb:.2f}MB) exceeds "
                    f"{self.MAX_AUDIO_SIZE_MB}MB limit."
                )

            try:
                os.rename(produced_path, output_path)
            except OSError:
                if os.path.exists(output_path):
                    print(f"Destination {output_path} already exists. Assuming other process won.")
                else:
                    raise

            print(f"yt-dlp downloaded audio successfully: {output_path}")
            return True

        except subprocess.TimeoutExpired:
            raise RuntimeError("yt-dlp audio download timed out.") from None
        except subprocess.CalledProcessError as e:
            failure = f"{e.stdout or ''} {e.stderr or ''}".lower()
            if any(marker in failure for marker in ("max filesize", "file_size_limit_exceeded", "exceeds size limit")):
                raise RuntimeError(
                    f"yt-dlp aborted download for {url} due to max filesize limit "
                    f"({self.MAX_AUDIO_SIZE_MB}MB)."
                ) from None
            raise RuntimeError("yt-dlp failed to download audio.") from None
        finally:
            # Clean up any leftover temp files
            try:
                temp_dir = os.path.dirname(temp_output_path)
                temp_base = os.path.basename(temp_output_path)
                if os.path.isdir(temp_dir):
                    for name in os.listdir(temp_dir):
                        if name.startswith(temp_base):
                            leftover = os.path.join(temp_dir, name)
                            if os.path.exists(leftover) and leftover != output_path:
                                try:
                                    os.remove(leftover)
                                except OSError:
                                    pass
            except OSError:
                pass

    def _download_direct(self, url, filename_prefix, force_format):
        retries = 3
        retry_delay = 2
        last_exception = None

        while retries > 0:
            try:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                                  'AppleWebKit/537.36 (KHTML, like Gecko) '
                                  'Chrome/129.0.0.0 Safari/537.36',
                    'Accept': 'audio/*,*/*;q=0.8',
                }
                with safe_get(url, stream=True, headers=headers, timeout=(10, 180)) as r:
                    r.raise_for_status()

                    if self._is_m3u8_url(url, r.headers):
                        return None, True  # signal caller to switch to yt-dlp

                    content_type = r.headers.get('Content-Type', '').lower()
                    if content_type.startswith(('text/', 'application/json', 'application/xml')):
                        raise RuntimeError("URL did not return audio.")

                    final_path, _, _, _ = self._determine_final_path(
                        url, filename_prefix, force_format, r.headers, is_m3u8=False,
                    )

                    content_length_str = r.headers.get('Content-Length')
                    if content_length_str:
                        cl = int(content_length_str)
                        if cl > self.MAX_AUDIO_SIZE_BYTES:
                            size_mb = cl / (1024 * 1024)
                            raise RuntimeError(
                                f"Audio content length ({size_mb:.2f}MB) exceeds "
                                f"limit of {self.MAX_AUDIO_SIZE_MB}MB. Aborted."
                            )

                    if os.path.exists(final_path) and os.path.getsize(final_path) > 0:
                        print(f"Audio '{os.path.basename(final_path)}' already exists (refined check).")
                        return final_path, False

                    temp_path = f"{final_path}.{os.getpid()}.{time.time()}.tmp"
                    os.makedirs(os.path.dirname(temp_path), exist_ok=True)
                    total = 0
                    try:
                        with open(temp_path, 'wb') as f:
                            for chunk in r.iter_content(chunk_size=8192 * 4):
                                if not chunk:
                                    continue
                                f.write(chunk)
                                total += len(chunk)
                                if total > self.MAX_AUDIO_SIZE_BYTES:
                                    raise RuntimeError(
                                        f"Audio download exceeded {self.MAX_AUDIO_SIZE_MB}MB "
                                        f"({total / (1024 * 1024):.2f}MB downloaded). Aborted."
                                    )

                        if total == 0:
                            raise RuntimeError(
                                f"Downloaded 0 bytes from {url}. Empty response."
                            )

                        try:
                            os.rename(temp_path, final_path)
                        except OSError:
                            if os.path.exists(final_path):
                                print(f"Destination {final_path} already exists. Assuming other process won.")
                            else:
                                raise
                    finally:
                        if os.path.exists(temp_path):
                            try:
                                os.remove(temp_path)
                            except OSError:
                                pass

                    print(f"Audio downloaded successfully: {final_path}")
                    return final_path, False

            except (requests.exceptions.ConnectionError,
                    requests.exceptions.Timeout,
                    requests.exceptions.ChunkedEncodingError) as e:
                retries -= 1
                last_exception = e
                print(f"Download of {url} failed with {type(e).__name__}. "
                      f"Retries left: {retries}. Error: {e}")
                if retries > 0:
                    time.sleep(retry_delay)
            except requests.exceptions.HTTPError as e:
                status = e.response.status_code if e.response is not None else None
                if status is not None and 500 <= status < 600:
                    retries -= 1
                    last_exception = e
                    print(f"Download of {url} failed with HTTP {status}. "
                          f"Retries left: {retries}. Error: {e}")
                    if retries > 0:
                        time.sleep(retry_delay)
                    continue
                raise RuntimeError(f"Failed to download audio from {url}. HTTP Error: {e}") from e

        raise RuntimeError(
            f"Failed to download audio from {url} after multiple retries."
        ) from last_exception

    # ---- Main entry ----
    def load_audio(self, url, filename_prefix="aud", force_format="mp3"):
        if not url or not url.strip():
            raise ValueError("URL input cannot be empty.")

        url = url.strip()

        # Local absolute path: load directly, skipping download and cache.
        if os.path.isabs(url):
            local_path = _resolve_local_audio_path(url)
            print(f"Local file detected, loading directly: {local_path}")
            audio, duration = self._load_audio_tensor(local_path)
            return (audio, duration)

        assert_static_url(url)
        is_m3u8_initially = self._is_m3u8_url(url)

        tentative_filepath, cache_dir, url_hash, actual_prefix = self._determine_final_path(
            url, filename_prefix, force_format, response_headers=None, is_m3u8=is_m3u8_initially,
        )

        # 1. Cache check
        cached = self._check_cache(cache_dir, actual_prefix, url_hash, force_format,
                                   is_m3u8_source=is_m3u8_initially)
        if cached:
            print(f"Found existing cached audio (hash match, size OK): {cached}")
            try:
                audio, duration = self._load_audio_tensor(cached)
                return (audio, duration)
            except Exception as e_load:
                print(f"Failed to load cached audio {cached}: {e_load}. Removing and re-downloading.")
                try:
                    os.remove(cached)
                except OSError:
                    pass

        print(f"Attempting to download audio from {url}...")

        final_path = None
        try:
            if is_m3u8_initially:
                target_path, _, _, _ = self._determine_final_path(
                    url, filename_prefix, force_format, response_headers=None, is_m3u8=True,
                )
                self._download_with_yt_dlp(url, target_path, force_format)
                final_path = target_path
            else:
                downloaded_path, is_hls = self._download_direct(
                    url, filename_prefix, force_format,
                )
                if is_hls:
                    print(f"URL {url} detected as M3U8 via GET headers. Switching to yt-dlp.")
                    target_path, _, _, _ = self._determine_final_path(
                        url, filename_prefix, force_format, response_headers=None, is_m3u8=True,
                    )
                    self._download_with_yt_dlp(url, target_path, force_format)
                    final_path = target_path
                else:
                    final_path = downloaded_path

            if not final_path or not os.path.exists(final_path):
                raise RuntimeError(
                    f"Audio file path not established after download. Expected around: "
                    f"{final_path or tentative_filepath}"
                )

            file_size = os.path.getsize(final_path)
            if file_size == 0:
                os.remove(final_path)
                raise RuntimeError(f"Audio file {final_path} is empty after download. Removed.")
            if file_size > self.MAX_AUDIO_SIZE_BYTES:
                size_mb = file_size / (1024 * 1024)
                os.remove(final_path)
                raise RuntimeError(
                    f"Audio file {final_path} ({size_mb:.2f}MB) exceeds "
                    f"{self.MAX_AUDIO_SIZE_MB}MB limit. Removed."
                )

            audio, duration = self._load_audio_tensor(final_path)
            print(f"Audio loaded: {final_path} ({duration:.2f}s, {audio['sample_rate']}Hz)")
            return (audio, duration)

        except UnsafeURLError:
            raise
        except RuntimeError:
            # Clean up problem files
            if final_path and os.path.exists(final_path):
                size = os.path.getsize(final_path)
                if size == 0 or size > self.MAX_AUDIO_SIZE_BYTES:
                    try:
                        os.remove(final_path)
                        print(f"Removed problematic file: {final_path}")
                    except OSError:
                        pass
            raise
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Network error for {url}: {e}") from e
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            raise RuntimeError(
                f"Unexpected error while processing audio {url}: {type(e).__name__} - {e}"
            ) from e
