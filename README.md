# audio cache

从本地绝对路径或远程地址读取音频，同时返回音频数据与时长。远程素材会在本地缓存，反复调试同一段配音时可以复用已下载的文件。

[节点索引](#catalog)　·　[打包说明](PACKAGING.md)　·　[原版说明](#original)

## 使用示例

```mermaid
flowchart LR
    A["填写远程音频地址"] --> B["设置文件名前缀"] --> C["下载并缓存素材"] --> D["读取音频与时长"]
    style A fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    style B fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    style C fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    style D fill:#ccfbf1,stroke:#0d9488,color:#134e4a
```

## 安装与定位

接口参考版本 **1.0.4**　·　**1** 个节点　·　部署基线 **Linux x86_64 / Python 3.12 / ComfyUI 0.48.1**

在已配置对应 Registry 的 ComfyUI 环境中，使用以下命令安装指定版本。`--no-deps` 会跳过依赖安装，运行时使用镜像和包内提供的依赖。

```bash
comfy node install comfyui-audio-cache-offline@1.0.4 --mode local --no-deps --exit-on-fail
```

重启 ComfyUI 后，在画布上双击并搜索 **Load Audio From URL (Cached)**。导入 API 工作流时，用下表中的 `class_type` 核对节点标识。

<a name="catalog"></a>

## 节点索引

点击节点名查看接线图。蓝色表示必填项，橙色表示可选项，绿色表示输出。`COMBO` 表示下拉选择。端口较多时，图中每组展示前四项，完整顺序见图下方的表格。

| 节点接线图 | 工作流 class_type | 必填 / 可选 | 输出类型 |
|:---|:---|---:|:---|
| [Load Audio From URL (Cached)](#node-1) | `LoadAudioFromURLCached_ZHO` | 3 / 0 | `AUDIO` · `FLOAT` |

<a name="node-1"></a>

### Load Audio From URL (Cached)

工作流标识 `LoadAudioFromURLCached_ZHO`　·　菜单 `MediaLoaders`

```mermaid
flowchart LR
    N["Load Audio From URL (Cached)"]
    A["filename_prefix · STRING<br/>force_format · STRING<br/>url · STRING"] -->|必填| N
    N -->|输出| Z["audio · AUDIO<br/>duration · FLOAT"]
    style N fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    style A fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    style Z fill:#ccfbf1,stroke:#0d9488,color:#134e4a
```

| 方向 | 端口或参数 | 数据类型 | 说明或取值 |
|:---|:---|:---|:---|
| 必填 | `filename_prefix` | `STRING` | 文本 |
| 必填 | `force_format` | `STRING` | 文本 |
| 必填 | `url` | `STRING` | 文本 |
| 输出 1 | `audio` | `AUDIO` | 音频 |
| 输出 2 | `duration` | `FLOAT` | 浮点数 |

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
