# Audio Cache

[简体中文](README.md) · English

## About

Load audio from a local path or URL and return its duration. Cache remote recordings for repeated runs.

**Features**

- Load recordings from absolute paths or remote URLs
- Cache remote files locally across runs
- Return audio and duration on separate outputs

<a name="catalog"></a>

[View parameters and wiring diagram](#ports)

## Examples

<details>
<summary>Cache remote audio and read its duration</summary>

Nodes · [Load Audio From URL (Cached)](#node-1)

![Cache remote audio and read its duration (Chinese diagram)](docs-cn/art/workflow.svg)

![Load Audio From URL (Cached) wiring diagram](docs-cn/art/node-001.svg)

</details>

## ComfyUI workflow

Start with [Load Audio From URL (Cached)](#node-1).

1. Enter the audio URL.
2. Set a filename prefix.
3. Download and cache the recording.
4. Read the audio and duration.

<a name="install"></a>

## Installation

Install [ComfyUI](https://github.com/Comfy-Org/ComfyUI) and `comfy-cli`, then configure the CLI to use the registry that hosts this version.

```bash
comfy node install comfyui-audio-cache-offline@1.0.4 --mode local --no-deps --exit-on-fail
```

`--no-deps` skips dependency installation. The package uses the libraries in the image and the bundle. Restart ComfyUI, double-click the canvas and search for `Load Audio From URL (Cached)`.

Reference environment · Linux x86_64 · Python 3.12 · ComfyUI 0.48.1

<a name="ports"></a>

## Parameters and wiring

<a name="node-1"></a>

<details>
<summary>Load Audio From URL (Cached)</summary>

Workflow ID `LoadAudioFromURLCached_ZHO` · Menu `MediaLoaders`

![Load Audio From URL (Cached) · wiring diagram](docs-cn/art/node-001.svg)

| Direction | Port or parameter | Type | Values or description |
|:---|:---|:---|:---|
| Required | `filename_prefix` | `STRING` | Text |
| Required | `force_format` | `STRING` | Text |
| Required | `url` | `STRING` | Text |
| Output 1 | `audio` | `AUDIO` | Audio |
| Output 2 | `duration` | `FLOAT` | Float |

</details>

---

[Packaging](PACKAGING.md) · [Original documentation](README.md#original)
