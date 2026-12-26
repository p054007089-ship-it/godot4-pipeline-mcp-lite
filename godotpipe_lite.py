#!/usr/bin/env python3
"""
GodotPipe Lite CLI (MIT Open-Core) — Zero-Dependency Python 3.9+ Godot 4 Read-Only Linter.
Strictly provides 3 read-only diagnostic commands:
  1. scan          — Parse project.godot & summarize Godot 4 asset counts
  2. lint-tres     — Catch fake/duplicate uid:// strings, broken res:// paths & undefined resource IDs
  3. lint-shaders  — Catch Godot 3 -> 4 .gdshader migration traps & syntax errors

Zero third-party packages. Zero outbound network calls. MIT License.
Full 8-tool local JSON-RPC 2.0 MCP Server + .tres generators + WAV loop auditor + scene search:
https://hocheung5.gumroad.com/l/godotpipe-mcp-godot4-pipeline
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FAKE_UID_PATTERNS = re.compile(
    r"^uid://(fake|todo|placeholder|test|dummy|example|0000|xxxx|changeme)",
    re.IGNORECASE,
)
VALID_UID_CHARS = re.compile(r"^uid://[a-zA-Z0-9_-]{6,32}$")


def scan_project(project_dir: str) -> dict[str, Any]:
    root = Path(project_dir).expanduser().resolve()
    if not root.is_dir():
        return {"ok": False, "error": f"Directory not found: {project_dir}"}

    proj_file = root / "project.godot"
    meta: dict[str, Any] = {
        "has_project_godot": proj_file.is_file(),
        "project_name": None,
        "config_version": None,
        "features": [],
        "main_scene": None,
        "renderer": None,
        "autoloads": {},
    }

    if proj_file.is_file():
        section = ""
        for raw_line in proj_file.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line or line.startswith(";"):
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip()
                continue
            if "=" not in line:
                continue
            k, v = [p.strip() for p in line.split("=", 1)]
            if section == "" and k == "config_version":
                try:
                    meta["config_version"] = int(v)
                except ValueError:
                    meta["config_version"] = v
            elif section == "application":
                if k == "config/name":
                    meta["project_name"] = v.strip('"')
                elif k == "run/main_scene":
                    meta["main_scene"] = v.strip('"')
                elif k == "config/features":
                    meta["features"] = re.findall(r'"([^"]+)"', v)
            elif section == "rendering" and "rendering_method" in k:
                meta["renderer"] = v.strip('"')
            elif section == "autoload":
                meta["autoloads"][k] = v.strip('"')

    counts = {
        "tscn": 0, "tres": 0, "gd": 0, "gdshader": 0,
        "png": 0, "wav": 0, "ogg": 0, "other": 0,
    }
    total_bytes = 0
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        total_bytes += p.stat().st_size
        ext = p.suffix.lower().lstrip(".")
        counts[ext if ext in counts else "other"] += 1

    return {
        "ok": True,
        "project_dir": str(root),
        "project_meta": meta,
        "file_counts": counts,
        "total_files": sum(counts.values()),
        "total_size_kb": round(total_bytes / 1024.0, 2),
    }


def lint_tres(project_dir: str) -> dict[str, Any]:
    root = Path(project_dir).expanduser().resolve()
    if not root.is_dir():
        return {"ok": False, "error": f"Directory not found: {project_dir}"}

    findings: list[dict[str, Any]] = []
    uid_registry: dict[str, list[str]] = {}
    scanned = 0

    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".tres", ".tscn"):
            continue
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        scanned += 1
        rel = p.relative_to(root).as_posix()
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()

        if lines:
            hdr_uid = re.search(r'uid="(uid://[^"]+)"', lines[0])
            if hdr_uid:
                u = hdr_uid.group(1)
                uid_registry.setdefault(u, []).append(rel)
                if FAKE_UID_PATTERNS.match(u) or not VALID_UID_CHARS.match(u):
                    findings.append({
                        "file": rel, "line": 1, "severity": "error",
                        "code": "SUSPICIOUS_OR_INVALID_UID",
                        "message": f"Suspicious or malformed header UID '{u}'. Remove fake uid:// so Godot 4 assigns a clean UID on import.",
                    })

        defined_ext_ids: set[str] = set()
        defined_sub_ids: set[str] = set()

        for lineno, line in enumerate(lines, 1):
            if line.startswith("[ext_resource"):
                m_path = re.search(r'path="(res://[^"]+)"', line)
                m_id = re.search(r'\bid="([^"]+)"', line)
                m_uid = re.search(r'uid="(uid://[^"]+)"', line)
                if m_id:
                    defined_ext_ids.add(m_id.group(1))
                if m_uid:
                    u = m_uid.group(1)
                    if FAKE_UID_PATTERNS.match(u) or not VALID_UID_CHARS.match(u):
                        findings.append({
                            "file": rel, "line": lineno, "severity": "error",
                            "code": "FAKE_EXT_RESOURCE_UID",
                            "message": f"Invalid/placeholder ext_resource UID '{u}'. Omit uid= instead of fabricating one.",
                        })
                if m_path:
                    res_rel = m_path.group(1)[len("res://"):]
                    if not (root / res_rel).exists():
                        findings.append({
                            "file": rel, "line": lineno, "severity": "error",
                            "code": "MISSING_EXT_RESOURCE",
                            "message": f"Referenced file does not exist on disk: {m_path.group(1)}",
                        })
            elif line.startswith("[sub_resource"):
                m_id = re.search(r'\bid="([^"]+)"', line)
                if m_id:
                    defined_sub_ids.add(m_id.group(1))
            else:
                for m_ref in re.finditer(r'ExtResource\(\s*"([^"]+)"\s*\)', line):
                    rid = m_ref.group(1)
                    if rid not in defined_ext_ids:
                        findings.append({
                            "file": rel, "line": lineno, "severity": "error",
                            "code": "UNDEFINED_EXT_RESOURCE_ID",
                            "message": f'ExtResource("{rid}") has no matching [ext_resource id="{rid}"].',
                        })
                for m_ref in re.finditer(r'SubResource\(\s*"([^"]+)"\s*\)', line):
                    sid = m_ref.group(1)
                    if sid not in defined_sub_ids:
                        findings.append({
                            "file": rel, "line": lineno, "severity": "error",
                            "code": "UNDEFINED_SUB_RESOURCE_ID",
                            "message": f'SubResource("{sid}") has no matching [sub_resource id="{sid}"].',
                        })

    for u, files in uid_registry.items():
        if len(files) > 1:
            findings.append({
                "file": files[0], "line": 1, "severity": "error",
                "code": "DUPLICATE_UID_COLLISION",
                "message": f"UID '{u}' is duplicated across multiple resources: {', '.join(files)}",
            })

    err_count = sum(1 for f in findings if f["severity"] == "error")
    return {
        "ok": True,
        "files_scanned": scanned,
        "error_count": err_count,
        "warning_count": len(findings) - err_count,
        "clean": err_count == 0,
        "findings": findings,
    }


def lint_single_gdshader(code: str, filename: str = "<inline>") -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    lines = code.splitlines()
    shader_type = None

    for lineno, raw in enumerate(lines, 1):
        line = raw.split("//", 1)[0]
        m_st = re.search(r"\bshader_type\s+(canvas_item|spatial|particles|sky|fog)\s*;", line)
        if m_st:
            shader_type = m_st.group(1)
        if re.search(r":\s*hint_color\b", line):
            issues.append({
                "file": filename, "line": lineno, "severity": "error",
                "code": "GODOT3_HINT_COLOR",
                "message": "Deprecated Godot 3 ': hint_color'. Use ': source_color' in Godot 4.x.",
            })
        if re.search(r"(:\s*hint_albedo\b|\bHINT_ALBEDO\b)", line):
            issues.append({
                "file": filename, "line": lineno, "severity": "error",
                "code": "GODOT3_HINT_ALBEDO",
                "message": "Deprecated Godot 3 'hint_albedo' / 'HINT_ALBEDO'. Use ': source_color' in Godot 4.x.",
            })
        if re.search(r":\s*hint_black_albedo\b", line):
            issues.append({
                "file": filename, "line": lineno, "severity": "error",
                "code": "GODOT3_HINT_BLACK_ALBEDO",
                "message": "Deprecated ': hint_black_albedo'. Use ': source_color, hint_default_black' in Godot 4.x.",
            })
        if re.search(r"\bSCREEN_TEXTURE\b", line):
            issues.append({
                "file": filename, "line": lineno, "severity": "error",
                "code": "GODOT3_SCREEN_TEXTURE",
                "message": "Deprecated built-in SCREEN_TEXTURE. Declare 'uniform sampler2D screen_texture : hint_screen_texture;' in Godot 4.x.",
            })
        if re.search(r"\bDEPTH_TEXTURE\b", line):
            issues.append({
                "file": filename, "line": lineno, "severity": "error",
                "code": "GODOT3_DEPTH_TEXTURE",
                "message": "Deprecated built-in DEPTH_TEXTURE. Declare 'uniform sampler2D depth_texture : hint_depth_texture;' in Godot 4.x.",
            })
        if re.search(r"^\s*uniform\s+.+[^;{}\s]\s*$", line) and not line.strip().endswith(","):
            issues.append({
                "file": filename, "line": lineno, "severity": "error",
                "code": "UNIFORM_MISSING_SEMICOLON",
                "message": "Uniform declaration appears to be missing a trailing semicolon ';'.",
            })

    if shader_type is None:
        issues.append({
            "file": filename, "line": 1, "severity": "error",
            "code": "MISSING_SHADER_TYPE",
            "message": "Missing required 'shader_type canvas_item;' (or spatial/particles/sky/fog) header.",
        })

    if shader_type == "canvas_item":
        for lineno, raw in enumerate(lines, 1):
            line = raw.split("//", 1)[0]
            if re.search(r"\bALBEDO\s*=", line):
                issues.append({
                    "file": filename, "line": lineno, "severity": "error",
                    "code": "SPATIAL_ALBEDO_IN_CANVAS_ITEM",
                    "message": "Assigned 'ALBEDO' inside a canvas_item shader. Use 'COLOR' in 2D canvas_item shaders.",
                })

    stripped = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    stripped = "\n".join(ln.split("//", 1)[0] for ln in stripped.splitlines())
    if stripped.count("{") != stripped.count("}"):
        issues.append({
            "file": filename, "line": len(lines), "severity": "error",
            "code": "UNBALANCED_BRACES",
            "message": f"Unbalanced curly braces: {stripped.count('{')} open vs {stripped.count('}')} close.",
        })
    if stripped.count("(") != stripped.count(")"):
        issues.append({
            "file": filename, "line": len(lines), "severity": "error",
            "code": "UNBALANCED_PARENS",
            "message": f"Unbalanced parentheses: {stripped.count('(')} open vs {stripped.count(')')} close.",
        })

    return issues


def lint_shaders(project_dir: str) -> dict[str, Any]:
    root = Path(project_dir).expanduser().resolve()
    if not root.is_dir():
        return {"ok": False, "error": f"Directory not found: {project_dir}"}

    all_issues: list[dict[str, Any]] = []
    scanned = 0
    for p in sorted(root.rglob("*.gdshader")):
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        scanned += 1
        all_issues.extend(lint_single_gdshader(p.read_text(encoding="utf-8", errors="replace"), p.relative_to(root).as_posix()))

    errs = sum(1 for i in all_issues if i["severity"] == "error")
    return {
        "ok": True,
        "files_scanned": scanned,
        "error_count": errs,
        "clean": errs == 0,
        "issues": all_issues,
    }


def _emit(data: dict[str, Any], as_json: bool) -> int:
    if as_json:
        print(json.dumps(data, indent=2))
    else:
        if not data.get("ok", True):
            print(f"[ERROR] {data.get('error', 'Unknown error')}")
            return 2
        if "project_meta" in data:
            m = data["project_meta"]
            print(f"GodotPipe Lite Scan: {m.get('project_name') or 'Unknown'} (config_version={m.get('config_version')}, renderer={m.get('renderer')})")
            print(f"Main scene: {m.get('main_scene')} | Files: {data['total_files']} ({data['total_size_kb']} KB)")
            print("Counts:", ", ".join(f"{k}={v}" for k, v in data["file_counts"].items() if v > 0))
        elif "findings" in data:
            print(f"GodotPipe Lite .tres/.tscn Lint: {data['files_scanned']} files scanned, {data['error_count']} error(s)")
            for f in data["findings"]:
                print(f"  [{f['severity'].upper()}] {f['file']}:{f['line']} {f['code']} - {f['message']}")
        elif "issues" in data:
            print(f"GodotPipe Lite .gdshader Lint: {data['files_scanned']} files scanned, {data['error_count']} error(s)")
            for i in data["issues"]:
                print(f"  [{i['severity'].upper()}] {i['file']}:{i['line']} {i['code']} - {i['message']}")
    if not data.get("ok", True):
        return 2
    if data.get("clean") is False:
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="godotpipe_lite.py",
        description="GodotPipe Lite (MIT) — Zero-dependency Godot 4 read-only linter CLI",
    )
    ap.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("scan", help="Parse project.godot and summarize project files")
    p1.add_argument("project_dir")

    p2 = sub.add_parser("lint-tres", help="Check .tres/.tscn for fake uid:// and broken res:// paths")
    p2.add_argument("project_dir")

    p3 = sub.add_parser("lint-shaders", help="Check .gdshader files for Godot 3 -> 4 migration traps")
    p3.add_argument("project_dir")

    args = ap.parse_args(argv)
    if args.cmd == "scan":
        return _emit(scan_project(args.project_dir), args.json)
    if args.cmd == "lint-tres":
        return _emit(lint_tres(args.project_dir), args.json)
    if args.cmd == "lint-shaders":
        return _emit(lint_shaders(args.project_dir), args.json)
    return 2


if __name__ == "__main__":
    sys.exit(main())
