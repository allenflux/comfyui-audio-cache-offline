import io
import math
import socket
import wave
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests


def test_unsafe_audio_url_is_not_retried(node_module, monkeypatch):
    request = Mock(side_effect=node_module.UnsafeURLError())
    monkeypatch.setattr(node_module, "safe_get", request)

    with pytest.raises(node_module.UnsafeURLError, match="URL 不允许"):
        node_module.LoadAudioFromURLCached().load_audio("  https://media.example/asset  ")
    request.assert_called_once()
    assert request.call_args.args[0] == "https://media.example/asset"


def test_audio_rejects_unsafe_url_before_cache(node_module, monkeypatch):
    cache = Mock()
    node = node_module.LoadAudioFromURLCached()
    monkeypatch.setattr(node, "_check_cache", cache)

    with pytest.raises(node_module.UnsafeURLError):
        node.load_audio("http://127.0.0.1/audio")
    cache.assert_not_called()


def test_audio_error_does_not_read_or_echo_response_body(node_module, monkeypatch):
    body = Mock(side_effect=AssertionError("must not read upstream content"))
    response = Mock(
        status_code=200, headers={"Content-Type": "text/plain"}, iter_content=body,
        text="UPSTREAM_FIXTURE", content=b"UPSTREAM_FIXTURE",
    )
    monkeypatch.setattr(node_module, "safe_get", Mock(return_value=nullcontext(response)))

    with pytest.raises(RuntimeError, match="URL did not return audio") as error:
        node_module.LoadAudioFromURLCached().load_audio("https://media.example/asset")
    assert "UPSTREAM_FIXTURE" not in str(error.value)
    body.assert_not_called()


def test_audio_size_limit_is_100_mb(node_module):
    node = node_module.LoadAudioFromURLCached
    assert node.MAX_AUDIO_SIZE_MB == 100
    assert node.MAX_AUDIO_SIZE_BYTES == 100 * 1024 * 1024


@pytest.mark.parametrize("offset", [-1, 0, 1], ids=["below", "at-limit", "above"])
def test_audio_content_length_size_limit(node_module, monkeypatch, offset):
    response = Mock(headers={"Content-Length": str(100 * 1024 * 1024 + offset)})
    response.iter_content.return_value = iter([b"audio fixture"])
    monkeypatch.setattr(node_module, "safe_get", Mock(return_value=nullcontext(response)))
    node = node_module.LoadAudioFromURLCached()
    url = "https://media.example/sample.wav"

    if offset > 0:
        with pytest.raises(RuntimeError, match="Audio content length .* exceeds limit of 100MB"):
            node._download_direct(url, "aud", "wav")
        response.iter_content.assert_not_called()
    else:
        path, is_hls = node._download_direct(url, "aud", "wav")
        assert not is_hls
        assert Path(path).read_bytes() == b"audio fixture"


@pytest.mark.parametrize("entry", ["https://media.example/media.m3u?token=fixture#fragment",
                                 "https://media.example/manifest"])
def test_audio_hls_detection_by_path_or_content_type(node_module, monkeypatch, entry):
    response = Mock(headers={"Content-Type": "application/vnd.apple.mpegurl"})
    request = Mock(return_value=nullcontext(response))
    monkeypatch.setattr(node_module, "safe_get", request)
    node = node_module.LoadAudioFromURLCached()
    download = Mock(side_effect=node_module.UnsafeURLError())
    monkeypatch.setattr(node, "_download_with_yt_dlp", download)

    with pytest.raises(node_module.UnsafeURLError):
        node.load_audio(entry)
    download.assert_called_once()
    response.iter_content.assert_not_called()
    assert request.call_count == (0 if ".m3u?" in entry else 1)


def test_audio_cache_hit_does_not_require_network(node_module, monkeypatch):
    url = "https://media.example/sample.wav"
    node = node_module.LoadAudioFromURLCached()
    target = Path(node._determine_final_path(url, "aud")[0])
    target.write_bytes(b"fixture")
    decode = Mock(return_value=({"sample_rate": 8000}, 1.0))
    request = Mock()
    monkeypatch.setattr(node, "_load_audio_tensor", decode)
    monkeypatch.setattr(node_module, "safe_get", request)

    assert node.load_audio(f"  {url}  ") == decode.return_value
    request.assert_not_called()


def test_audio_ffmpeg_fallback_retains_stereo_and_sample_rate(node_module, tmp_path):
    source = tmp_path / "source.wav"
    with wave.open(str(source), "wb") as pcm:
        pcm.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        pcm.writeframes(b"\0" * 1600)
    output = node_module.LoadAudioFromURLCached()._ffmpeg_convert_to_wav(str(source))

    assert output == f"{source}.converted.wav"
    with wave.open(output, "rb") as pcm:
        assert pcm.getnchannels() == 2
        assert pcm.getframerate() == 44100


@pytest.mark.parametrize("url", ["", None, "  "])
def test_audio_is_changed_allows_empty_url(node_module, url):
    node = node_module.LoadAudioFromURLCached()
    assert math.isnan(node.IS_CHANGED(url))
    with pytest.raises(ValueError, match="URL input cannot be empty"):
        node.load_audio(url)


def test_audio_is_changed_rejects_nonempty_unsafe_url(node_module):
    with pytest.raises(node_module.UnsafeURLError):
        node_module.LoadAudioFromURLCached.IS_CHANGED("file:///fixture")


def test_transient_dns_error_reaches_audio_retry(node_module, monkeypatch):
    url = "https://media.example/sample.wav"
    node = node_module.LoadAudioFromURLCached()
    dns = Mock(side_effect=[
        socket.gaierror(socket.EAI_AGAIN, "temporary DNS error"),
        [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("1.1.1.1", 443))],
    ])
    response = requests.Response()
    response.url, response.status_code = url, 200
    response.headers["Content-Type"] = "audio/wav"
    response.raw = io.BytesIO(b"fixture")
    send = Mock(return_value=response)
    decode = Mock(return_value=({"sample_rate": 8000}, 1.0))
    monkeypatch.setattr(socket, "getaddrinfo", dns)
    monkeypatch.setattr(requests.Session, "request", send)
    monkeypatch.setattr(node, "_load_audio_tensor", decode)
    monkeypatch.setattr(node_module.time, "sleep", Mock())

    assert node.load_audio(url) == decode.return_value
    assert dns.call_count == 2
    send.assert_called_once()
