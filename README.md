# GodotPipe Lite — Zero-Dependency Godot 4 Linter CLI (Open-Core for GodotPipe MCP)

[![License: MIT](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)
[![Python: 3.9+ Stdlib Only](https://img.shields.io/badge/Python-3.9%2B_Zero_Deps-blue.svg)](#quick-start)
[![Godot: 4.x Specs](https://img.shields.io/badge/Godot-4.x_format%3D3-orange.svg)](#what-is-included-in-this-free-mit-repo)

**A lightweight, zero-dependency Python 3.9+ CLI linter for Godot 4 projects** — catch broken `uid://` references, Godot 3 → 4 `.gdshader` migration traps (`SCREEN_TEXTURE`, `HINT_ALBEDO`, `hint_color`), and missing `res://` assets in milliseconds without installing third-party Python packages.

<p align="center">
  <strong><a href="https://p054007089.itch.io/godotpipe-mcp-godot4-pipeline" target="_blank" rel="noopener">▶ Launch Free Browser .gdshader / .tres Inspector on itch.io (Zero Signup)</a></strong>
  &nbsp;&middot;&nbsp;
  <a href="https://p054007089.itch.io/godotpipe-mcp-godot4-pipeline" target="_blank" rel="noopener">Full 8-Tool Local MCP Server + CLI ($2.99)</a>
  &nbsp;&middot;&nbsp;
  <a href="https://itch.io/s/251082/complete-indie-retro-game-dev-6-pack-mega-bundle-cc0" target="_blank" rel="noopener">6-Pack CC0 Bundle ($4.99 &middot; 58% Off)</a>
</p>

---

## Why This Exists

When using AI coding assistants (**Claude Code, Cursor, Codex, Antigravity, Windsurf**) or fast game-jam pipelines on Godot 4 projects, four bugs happen over and over:
1. **Hardcoded fake `uid://` strings** pasted into `.tres` / `.tscn` files that trigger broken import cache warnings.
2. **Legacy Godot 3 shader syntax** (`SCREEN_TEXTURE`, `HINT_ALBEDO`, `hint_color`, missing `shader_type canvas_item;`) breaking `.gdshader` compilation.
3. **Repetitive manual `.tres` boilerplate** for 9-slice `StyleBoxTexture`, horizontal `SpriteFrames`, and 5-channel `StandardMaterial3D` packs.
4. **Clicking or clipping `.wav` loops** that only show up after importing audio into a build.

This repository open-sources the **free MIT diagnostic Lite CLI (`godotpipe_lite.py`)** plus a minimal **2-tool read-only `stdio` MCP server (`godotpipe_lite_server.py`)** using **100% Python 3.9+ standard library** (zero `pip install`).

## Example Output (Synthetic Fixture, `<50 ms`)

```text
$ python3 godotpipe_lite.py lint-shaders ./my_godot4_game
[ERROR] shaders/water.gdshader:4  Legacy Godot 3 `SCREEN_TEXTURE` (use `uniform sampler2D ... : hint_screen_texture`)
[ERROR] shaders/hit.gdshader:9    Legacy Godot 3 `hint_color` (use `source_color`)
$ python3 godotpipe_lite.py lint-tres ./my_godot4_game
[WARN]  ui/panel.tres:1           Missing/malformed `uid://` (remove hardcoded fake UID so Godot assigns one)
[ERROR] scenes/hero.tscn:12       Unresolved `res://sprites/hero_idle.png`
```

*(Example illustrates the exact rule classes covered; exact formatting depends on your project files.)*

## What Is Included in This Free MIT Repo

| Command | What It Checks (Read-Only, Zero External Deps) |
| :--- | :--- |
| `python3 godotpipe_lite.py scan <project_dir>` | Parses `project.godot` and summarizes scenes, scripts, shaders, textures, and audio files. |
| `python3 godotpipe_lite.py lint-tres <project_dir>` | Flags malformed/duplicate/hardcoded fake `uid://` references and unresolved `res://` paths in `.tres` / `.tscn`. |
| `python3 godotpipe_lite.py lint-shaders <project_dir>` | Catches Godot 3 → 4 shader migration issues (`SCREEN_TEXTURE`, `HINT_ALBEDO`, `hint_color`, missing `shader_type`, unbalanced braces). |

## Quick Start (Zero `pip install`)

```bash
git clone https://github.com/p054007089-ship-it/godot4-pipeline-mcp-lite.git
cd godot4-pipeline-mcp-lite

# Scan a Godot 4 project folder
python3 godotpipe_lite.py scan /path/to/your_godot4_project

# Catch fake uid:// strings & broken res:// paths
python3 godotpipe_lite.py lint-tres /path/to/your_godot4_project

# Catch Godot 3 -> 4 .gdshader traps before opening the editor
python3 godotpipe_lite.py lint-shaders /path/to/your_godot4_project
```

Want to test a single `.gdshader` or `.tres` snippet without cloning? Run the zero-signup browser Inspector directly on [itch.io](https://p054007089.itch.io/godotpipe-mcp-godot4-pipeline).

## Free Open-Core Lite (MIT) vs. Optional GodotPipe MCP Pro

If you want your AI coding agent (**Claude Code, Cursor, Codex, Antigravity, Windsurf**) to invoke linting, `.tres` generation, WAV loop auditing, and `.tscn` scene search directly over **JSON-RPC 2.0 `stdio` MCP**:

| Capability | This Free Lite Repo (MIT) | [GodotPipe MCP Pro ($2.99 on itch.io)](https://p054007089.itch.io/godotpipe-mcp-godot4-pipeline) |
| :--- | :---: | :---: |
| `godot_project_overview` (CLI + MCP) | Included (CLI + MCP) | Included (CLI + MCP) |
| `godot_lint_tres_uids` (CLI + MCP) | Included (CLI + MCP) | Included (CLI + MCP) |
| `lint-shaders` / `godot_lint_gdshader` | CLI only | Included (CLI + MCP) |
| **Minimal `stdio` MCP Server (`godotpipe_lite_server.py`, 2 read-only tools)** | **Included** | — |
| **Full JSON-RPC 2.0 `stdio` MCP Server (`godotpipe_mcp_server.py`, 8 tools)** | — | **Included** (Zero pip deps + 5 IDE config templates) |
| **`godot_generate_9slice_tres`** (`StyleBoxTexture` generator, 0 fake UIDs) | — | **Included** |
| **`godot_generate_spriteframes_tres`** (Horizontal strip → `SpriteFrames`) | — | **Included** |
| **`godot_generate_pbr_material_tres`** (`StandardMaterial3D` 5-map builder) | — | **Included** |
| **`godot_audit_audio_loops`** (Stdlib `.wav` peak dBFS, DC offset & seam jump) | — | **Included** |
| **`godot_search_scene_nodes`** (`.tscn` node, script & signal search) | — | **Included** |
| Full `--json` CI CLI + Automated `unittest` E2E Suite + Offline Pro HTML | — | **Included** |

### Example MCP Client Config (Free Lite 2-Tool `godotpipe_lite_server.py`)

Logs go strictly to `stderr`; `stdout` carries JSON-RPC 2.0 only. Use this snippet in Claude Code (`.mcp.json`) or Cursor (`.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "godotpipe-lite": {
      "command": "python3",
      "args": ["/absolute/path/to/godot4-pipeline-mcp-lite/godotpipe_lite_server.py"]
    }
  }
}
```

### Example MCP Client Config (Pro 8-Tool `godotpipe_mcp_server.py`)

```json
{
  "mcpServers": {
    "godotpipe": {
      "command": "python3",
      "args": ["/absolute/path/to/godotpipe_mcp_server.py"]
    }
  }
}
```

## Verification & Scope Disclosure

- Built strictly with **Python 3.9+ standard library** (zero third-party pip packages, zero outbound network telemetry).
- The Lite CLI and Pro MCP server are validated by automated `python3 -m unittest` E2E suites (verifying JSON-RPC 2.0 `initialize` → `tools/list` → all 8 `tools/call` on synthetic Godot 4 project fixtures).
- Generated `.tres` files follow Godot 4.x `format=3` text specifications with zero hardcoded fake `uid://` strings; this tool operates directly on project files and does not require a running Godot Editor GUI binary.
- AI coding and documentation assistants were used during authoring. Released under the **MIT License**.

## Related Free Daily Resource

- **PaperGrid27 Visual Studio (10 Free Offline PlayCanvas / WebGL2 / Blender Works)**: Browse live interactive demos — [papergrid27-visual-tasks gallery](https://p054007089-ship-it.github.io/papergrid27-visual-tasks/).
- **AI Builder & MCP Signal Daily (Free Top-5 Archive)**: Ad-free primary-source links verified `HTTP 200` (zero social-platform scraping, zero copied articles) — [read on GitHub](https://github.com/p054007089-ship-it/daily-ai-signal-digest) or [subscribe to the full 4-track briefing on Gumroad ($2.88/mo or $25/yr · Pro $9.99/mo or $89/yr)](https://hocheung5.gumroad.com/l/ai-builder-signal-daily).

## Glama MCP Server Listing

[![godot4-pipeline-mcp-lite MCP server](https://glama.ai/mcp/servers/p054007089-ship-it/godot4-pipeline-mcp-lite/badges/score.svg)](https://glama.ai/mcp/servers/p054007089-ship-it/godot4-pipeline-mcp-lite)

Browse tools, check the quality score, or test this server online via [MCP Inspector](https://glama.ai/mcp/inspector) on its [Glama listing](https://glama.ai/mcp/servers/p054007089-ship-it/godot4-pipeline-mcp-lite).
