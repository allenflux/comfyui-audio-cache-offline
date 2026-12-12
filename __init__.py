# comfyui-audio-cache/__init__.py

print(f"[DEBUG] comfyui-audio-cache/__init__.py: Initial __name__ = {__name__}")
print(f"[DEBUG] comfyui-audio-cache/__init__.py: Initial __package__ = {__package__}")

try:
    from .nodes import LoadAudioFromURLCached
    print("[INFO] comfyui-audio-cache: Successfully imported Node classes from .nodes")
except ImportError as e:
    print(f"[CRITICAL ERROR] comfyui-audio-cache: Failed to import Node classes from .nodes. Error: {e}")
    print(f"[CRITICAL ERROR] comfyui-audio-cache: Node will NOT be available. Check Python environment and file paths.")
    raise RuntimeError(f"Failed to import Node classes from '.nodes' for comfyui-audio-cache: {e}") from e
except Exception as e_gen:
    print(f"[CRITICAL ERROR] comfyui-audio-cache: An unexpected error occurred during import of .nodes. Error: {e_gen}")
    raise RuntimeError(f"Unexpected error importing for comfyui-audio-cache: {e_gen}") from e_gen


NODE_CLASS_MAPPINGS = {
    "LoadAudioFromURLCached_ZHO": LoadAudioFromURLCached,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "LoadAudioFromURLCached_ZHO": "Load Audio From URL (Cached)",
}

__all__ = ['NODE_CLASS_MAPPINGS', 'NODE_DISPLAY_NAME_MAPPINGS']

print("----------------------------------------------------")
print("ComfyUI-Audio-Cache: Node Mappings Registered.")
if "LoadAudioFromURLCached_ZHO" in NODE_CLASS_MAPPINGS:
    print(f"  Audio Node: '{NODE_DISPLAY_NAME_MAPPINGS['LoadAudioFromURLCached_ZHO']}' -> {NODE_CLASS_MAPPINGS['LoadAudioFromURLCached_ZHO'].__name__}")
print("----------------------------------------------------")
