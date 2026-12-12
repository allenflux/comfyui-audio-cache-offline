from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("entry", ["IS_CHANGED", "load_audio"])
@pytest.mark.parametrize("use_symlink", [False, True])
def test_rejects_files_outside_input(node_module, tmp_path, monkeypatch, entry, use_symlink):
    outside = tmp_path / "outside.wav"
    outside.touch()
    path = outside
    if use_symlink:
        path = tmp_path / "input" / "linked.wav"
        path.symlink_to(outside)
    node = node_module.LoadAudioFromURLCached()
    load = Mock(return_value=(object(), 1.0))
    monkeypatch.setattr(node, "_load_audio_tensor", load)

    with pytest.raises(ValueError, match="URL 不允许"):
        getattr(node, entry)(str(path))
    load.assert_not_called()


def test_reads_resolved_path_inside_input(node_module, tmp_path, monkeypatch):
    source = tmp_path / "input" / "source.wav"
    source.touch()
    alias = source.with_name("alias.wav")
    alias.symlink_to(source)
    node = node_module.LoadAudioFromURLCached()
    load = Mock(return_value=(object(), 1.0))
    monkeypatch.setattr(node, "_load_audio_tensor", load)

    assert node.IS_CHANGED(str(alias)) == node.IS_CHANGED(str(source))
    assert node.load_audio(str(alias)) == load.return_value
    load.assert_called_once_with(str(source.resolve()))
