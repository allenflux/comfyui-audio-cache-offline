<h1 align="center"><img width="100%" src="docs-cn/art/header.svg" alt="Audio Cache · 缓存远程配音并读取音频时长"></h1>

<p align="center"><a href="#catalog"><img src="docs-cn/art/catalog.svg" alt="节点索引" width="144"></a>　<a href="#install"><img src="docs-cn/art/setup.svg" alt="安装指南" width="144"></a></p>

从本地绝对路径或远程地址读取音频，同时返回音频数据与时长。远程素材会在本地缓存，反复调试同一段配音时可以复用已下载的文件。

## 使用示例

![填写远程音频地址 → 设置文件名前缀 → 下载并缓存素材 → 读取音频与时长](docs-cn/art/workflow.svg)

<a name="install"></a>

## 安装与定位

接口参考版本 **1.0.4**　·　**1** 个节点　·　部署基线 **Linux x86_64 / Python 3.12 / ComfyUI 0.48.1**

配置好对应的 Registry 后，执行以下命令。`--no-deps` 会跳过依赖安装，运行时使用镜像和包内提供的依赖。

```bash
comfy node install comfyui-audio-cache-offline@1.0.4 --mode local --no-deps --exit-on-fail
```

重启 ComfyUI 后，在画布上双击并搜索 **Load Audio From URL (Cached)**。导入 API 工作流时，用下表中的 `class_type` 核对节点标识。

<a name="catalog"></a>

## 节点索引

点击节点名查看接线图。实线表示必填输入或输出，虚线表示可选输入。`COMBO` 表示下拉选择。端口较多时，图中每组展示前四项，完整顺序见图下方的表格。

| 节点接线图 | 工作流 class_type | 必填 / 可选 | 输出类型 |
|:---|:---|---:|:---|
| [Load Audio From URL (Cached)](#node-1) | `LoadAudioFromURLCached_ZHO` | 3 / 0 | `AUDIO` · `FLOAT` |

<a name="node-1"></a>

### Load Audio From URL (Cached)

工作流标识 `LoadAudioFromURLCached_ZHO`　·　菜单 `MediaLoaders`

![Load Audio From URL (Cached) · 接线图](docs-cn/art/node-001.svg)

| 方向 | 端口或参数 | 数据类型 | 说明或取值 |
|:---|:---|:---|:---|
| 必填 | `filename_prefix` | `STRING` | 文本 |
| 必填 | `force_format` | `STRING` | 文本 |
| 必填 | `url` | `STRING` | 文本 |
| 输出 1 | `audio` | `AUDIO` | 音频 |
| 输出 2 | `duration` | `FLOAT` | 浮点数 |

## 参考资料

[打包说明](PACKAGING.md)　 / 　[原版说明](#original)

<a name="original"></a>

## 原版说明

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
