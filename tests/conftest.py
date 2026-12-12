import importlib.util
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def node_module(tmp_path, monkeypatch):
    package = types.ModuleType("cached_audio_test")
    package.__path__ = [str(Path(__file__).resolve().parents[1])]
    monkeypatch.setitem(sys.modules, package.__name__, package)
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    folder_paths = types.ModuleType("folder_paths")
    folder_paths.get_input_directory = lambda: str(input_dir)
    monkeypatch.setitem(sys.modules, "folder_paths", folder_paths)
    spec = importlib.util.spec_from_file_location(
        f"{package.__name__}.nodes", Path(package.__path__[0]) / "nodes.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
