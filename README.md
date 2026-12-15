# Audio Cache

简体中文 · [English](README.en.md)

## 简介

从本地绝对路径或远程地址读取音频，同时返回音频数据与时长。

**主要功能**

- 支持本地绝对路径与远程音频地址
- 在本地缓存远程文件供后续运行复用
- 单独输出音频数据和时长

<a name="catalog"></a>

[查看参数与接线图](#ports)

## 示例

<details>
<summary>缓存远程音频并读取时长</summary>

相关节点　[Load Audio From URL (Cached)](#node-1)

![缓存远程音频并读取时长](docs-cn/art/workflow.svg)

![Load Audio From URL (Cached) 接线图](docs-cn/art/node-001.svg)

</details>

## ComfyUI 工作流

在画布上添加 [Load Audio From URL (Cached)](#node-1)。

输入音频的本地绝对路径或远程地址，同时取得音频和时长。远程文件会缓存在本地，反复调整配音与画面对齐时可以复用。

<a name="install"></a>

## 安装

先安装 [ComfyUI](https://github.com/Comfy-Org/ComfyUI) 和 `comfy-cli`，将 CLI 指向提供此版本的 Registry。

```bash
comfy node install comfyui-audio-cache-offline@1.0.4 --mode local --no-deps --exit-on-fail
```

`--no-deps` 会跳过依赖安装，运行时使用镜像和包中已有的依赖。重启 ComfyUI 后，双击画布搜索 `Load Audio From URL (Cached)`。

参考环境为 Linux x86_64、Python 3.12 和 ComfyUI 0.48.1。

<a name="ports"></a>

## 参数与接线图

<a name="node-1"></a>

<details>
<summary>Load Audio From URL (Cached)</summary>

工作流标识 `LoadAudioFromURLCached_ZHO`　·　菜单 `MediaLoaders`

![Load Audio From URL (Cached) · 接线图](docs-cn/art/node-001.svg)

| 方向 | 端口或参数 | 数据类型 | 说明或取值 |
|:---|:---|:---|:---|
| 必填 | `filename_prefix` | `STRING` | 文本 |
| 必填 | `force_format` | `STRING` | 文本 |
| 必填 | `url` | `STRING` | 文本 |
| 输出 1 | `audio` | `AUDIO` | 音频 |
| 输出 2 | `duration` | `FLOAT` | 浮点数 |

</details>

---

[打包说明](PACKAGING.md)

<a name="original"></a>

<details>
<summary>展开查看原有文档、来源与版本说明</summary>

# comfyui-audio-cache-offline

Offline-ready, memory-guarded ComfyUI custom node pack (`comfyui-audio-cache`) prepared for air-gapped deployments and memory-bounded containers.

## Offline & Stability Hardening

- **Preflight RAM/VRAM OOM protection (`_offline_memory.py`)**: Guards large (`>= 64 MiB`) tensor allocations, concatenations, upscales, and batch repeats (`0` call sites) via ComfyUI `comfy.memory_management.check_cpu_allocation` (with cgroup v2/v1 fallback) and GPU free VRAM checks.
- **Zero startup/runtime pip installs**: Removed `install.py` / `requirements.txt` (`dependencies = []` in `pyproject.toml`) and neutralized `0` runtime pip call(s).
- **Offline-first model loading**: Enforced `local_files_only=True` on `0` HuggingFace loader/download call(s) (overridable via `COMFYUI_OFFLINE_ALLOW_DOWNLOAD=1`).
- **CPU-only & headless safety**: Guarded `0` `torch.cuda.empty_cache()` call(s) and `0` top-level `PromptServer.instance` reference(s).
- **Public sanitization**: 单测内网IP示例脱敏.
- **Built-in offline fallbacks**: none required.


</details>
