import socket
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest


PUBLIC_URL = "https://media.example/fixture.m3u8"
PUBLIC_ANSWERS = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", ("1.1.1.1", 443))]


def test_audio_rejects_unsafe_ytdlp_destination(node_module, monkeypatch, tmp_path):
    run = Mock()
    monkeypatch.setattr(node_module.subprocess, "run", run)

    with pytest.raises(node_module.UnsafeURLError):
        node_module.LoadAudioFromURLCached()._download_with_yt_dlp(
            "http://127.0.0.1/fixture.m3u8", tmp_path / "out.mp3", "mp3",
        )
    run.assert_not_called()


def test_audio_checks_destination_before_ytdlp(node_module, monkeypatch, tmp_path):
    node = node_module.LoadAudioFromURLCached()
    dns = Mock(return_value=PUBLIC_ANSWERS)
    monkeypatch.setattr(socket, "getaddrinfo", dns)
    monkeypatch.setattr(node_module.shutil, "which", Mock(return_value="/test/yt-dlp"))

    def run(command, **kwargs):
        dns.assert_called_once()
        assert command[0] == "yt-dlp"
        assert "--ignore-config" in command and "--no-playlist" in command
        assert "--enable-file-urls" not in command
        assert command[command.index("--max-filesize") + 1] == "100M"
        assert command[-2:] == ["--", PUBLIC_URL]
        Path(command[command.index("-o") + 1] + ".mp3").write_bytes(b"fixture")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(node_module.subprocess, "run", run)
    target = tmp_path / "out.mp3"
    assert node._download_with_yt_dlp(PUBLIC_URL, target, "mp3")
    assert target.read_bytes() == b"fixture"


@pytest.mark.parametrize(("status", "stderr", "expected"), [
    (1, "STDERR_FIXTURE", "failed to download audio"),
    (0, "STDERR_FIXTURE", "produced no audio file"),
    (1, "max filesize STDERR_FIXTURE", "max filesize limit"),
    (0, "file_size_limit_exceeded STDERR_FIXTURE", "max filesize limit"),
])
def test_audio_ytdlp_errors_do_not_echo_output(node_module, monkeypatch, tmp_path, capsys, status, stderr, expected):
    node = node_module.LoadAudioFromURLCached()
    monkeypatch.setattr(socket, "getaddrinfo", Mock(return_value=PUBLIC_ANSWERS))
    monkeypatch.setattr(node_module.shutil, "which", Mock(return_value="/test/yt-dlp"))

    output = tmp_path / "downloads"
    output.mkdir()

    def run(command, **kwargs):
        template = command[command.index("-o") + 1]
        Path(template + ".part").write_bytes(b"")
        if status:
            raise subprocess.CalledProcessError(status, command, output="STDOUT_FIXTURE", stderr=stderr)
        return subprocess.CompletedProcess(command, status, stdout="STDOUT_FIXTURE", stderr=stderr)

    monkeypatch.setattr(node_module.subprocess, "run", run)
    with pytest.raises(RuntimeError, match=expected) as error:
        node._download_with_yt_dlp(PUBLIC_URL, output / "out.mp3", "mp3")

    assert "FIXTURE" not in str(error.value)
    assert "FIXTURE" not in capsys.readouterr().out
    assert not list(output.iterdir())
