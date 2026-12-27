#!/usr/bin/env python3
"""
GodotPipe Lite v1.1.0 - minimal read-only JSON-RPC 2.0 stdio MCP server for Godot 4.

Pure Python 3.9+ standard library. Zero network calls, zero file writes, never
executes external binaries. All diagnostic logging goes strictly to stderr;
stdout carries only single-line JSON-RPC 2.0 messages.

Exposed tools (2, read-only):
  - godot_project_overview  parse project.godot and summarize Godot 4 file counts
  - godot_lint_tres_uids    check .tres/.tscn for fake uid:// and broken res:// paths
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

# Ensure sibling import works even under `python3 -I`
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import godotpipe_lite as lite  # noqa: E402

SERVER_NAME = "godot4-pipeline-mcp-lite"
SERVER_VERSION = "1.1.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-03-26", "2024-11-05")

TOOLS: list[dict[str, Any]] = [
    {
        "name": "godot_project_overview",
        "description": (
            "Read-only scan of a Godot 4 project folder: parses project.godot metadata "
            "(name, config_version, renderer, main_scene, autoloads) and summarizes file counts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_dir": {
                    "type": "string",
                    "description": "Path to the Godot 4 project directory.",
                },
            },
            "required": ["project_dir"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "godot_lint_tres_uids",
        "description": (
            "Read-only static check of .tres and .tscn files for suspicious/placeholder "
            "uid:// strings, duplicate UID collisions, unresolved res:// paths, and undefined "
            "ExtResource/SubResource IDs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_dir": {
                    "type": "string",
                    "description": "Path to the Godot 4 project directory.",
                },
            },
            "required": ["project_dir"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]


def _log(msg: str) -> None:
    sys.stderr.write(f"[{SERVER_NAME}] {msg}\n")
    sys.stderr.flush()


def _send(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def _rpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_response(payload: dict[str, Any], is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "isError": bool(is_error),
    }


def _validate_project_dir(args: dict[str, Any]) -> tuple[str | None, dict[str, Any] | None]:
    extra = set(args.keys()) - {"project_dir"}
    if extra:
        return None, _tool_response({"ok": False, "error": f"Unknown argument(s): {sorted(extra)}"}, is_error=True)
    proj = args.get("project_dir")
    if not isinstance(proj, str) or not proj.strip():
        return None, _tool_response({"ok": False, "error": "`project_dir` must be a non-empty string."}, is_error=True)
    return proj, None


def handle_message(msg: Any) -> dict[str, Any] | None:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _rpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request")
    method = msg.get("method")
    if not isinstance(method, str):
        return _rpc_error(msg.get("id"), -32600, "Invalid Request: method must be a string")
    is_notification = "id" not in msg
    req_id = msg.get("id")
    params = msg.get("params")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return None if is_notification else _rpc_error(req_id, -32602, "Invalid params: expected object")

    if method == "notifications/initialized" or (is_notification and method.startswith("notifications/")):
        return None
    if is_notification:
        return None

    if method == "initialize":
        req_ver = params.get("protocolVersion")
        proto = req_ver if req_ver in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
        return _rpc_result(
            req_id,
            {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )
    if method == "ping":
        return _rpc_result(req_id, {})
    if method == "tools/list":
        return _rpc_result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _rpc_error(req_id, -32602, "Invalid params: arguments must be an object")
        try:
            if name == "godot_project_overview":
                proj, err = _validate_project_dir(arguments)
                if err is not None:
                    return _rpc_result(req_id, err)
                res = lite.scan_project(proj)  # type: ignore[arg-type]
                return _rpc_result(req_id, _tool_response(res, is_error=(not res.get("ok"))))
            if name == "godot_lint_tres_uids":
                proj, err = _validate_project_dir(arguments)
                if err is not None:
                    return _rpc_result(req_id, err)
                res = lite.lint_tres(proj)  # type: ignore[arg-type]
                return _rpc_result(req_id, _tool_response(res, is_error=(not res.get("ok"))))
            return _rpc_error(req_id, -32601, f"Unknown tool: {name}")
        except Exception as exc:  # noqa: BLE001
            _log(f"tool error ({name}): {type(exc).__name__}: {exc}")
            return _rpc_result(req_id, _tool_response({"ok": False, "error": f"{type(exc).__name__}: {exc}"}, is_error=True))
    return _rpc_error(req_id, -32601, f"Method not found: {method}")


def serve() -> int:
    _log(f"starting {SERVER_VERSION} on stdio (2 read-only tools)")
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            _log(f"parse error: {exc.msg}")
            _send(_rpc_error(None, -32700, f"Parse error: {exc.msg}"))
            continue
        reply = handle_message(msg)
        if reply is not None:
            _send(reply)
    _log("stdin closed, exiting")
    return 0


if __name__ == "__main__":
    sys.exit(serve())
