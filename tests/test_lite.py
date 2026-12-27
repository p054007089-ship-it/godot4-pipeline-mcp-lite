#!/usr/bin/env python3
"""Unit tests for GodotPipe Lite CLI (MIT Open-Core — strictly 3 read-only commands)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LITE = Path(__file__).resolve().parent.parent / "godotpipe_lite.py"


class TestGodotPipeLite(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self._tmp.name)
        (self.proj / "project.godot").write_text(
            'config_version=5\n\n[application]\nconfig/name="LiteFixture"\n'
            'run/main_scene="res://main.tscn"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n',
            encoding="utf-8",
        )
        (self.proj / "bad.tres").write_text(
            '[gd_resource type="StyleBoxTexture" load_steps=2 format=3 uid="uid://fake999"]\n'
            '[ext_resource type="Texture2D" path="res://missing.png" id="1_x"]\n'
            '[resource]\ntexture = ExtResource("1_x")\n',
            encoding="utf-8",
        )
        (self.proj / "broken.gdshader").write_text(
            "shader_type canvas_item;\nuniform vec4 c : hint_color = vec4(1.0);\n"
            "void fragment() { vec4 s = texture(SCREEN_TEXTURE, SCREEN_UV); ALBEDO = s.rgb; }\n",
            encoding="utf-8",
        )
        (self.proj / "clean.gdshader").write_text(
            "shader_type canvas_item;\nuniform vec4 c : source_color = vec4(1.0);\n"
            "void fragment() { COLOR = texture(TEXTURE, UV) * c; }\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_scan_command(self) -> None:
        r = subprocess.run([sys.executable, str(LITE), "--json", "scan", str(self.proj)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        d = json.loads(r.stdout)
        self.assertEqual(d["project_meta"]["project_name"], "LiteFixture")
        self.assertEqual(d["file_counts"]["gdshader"], 2)

    def test_lint_tres_catches_fake_uid_and_missing_res(self) -> None:
        r = subprocess.run([sys.executable, str(LITE), "--json", "lint-tres", str(self.proj)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        d = json.loads(r.stdout)
        codes = {f["code"] for f in d["findings"]}
        self.assertIn("SUSPICIOUS_OR_INVALID_UID", codes)
        self.assertIn("MISSING_EXT_RESOURCE", codes)

    def test_lint_shaders_catches_godot3_traps(self) -> None:
        r = subprocess.run([sys.executable, str(LITE), "--json", "lint-shaders", str(self.proj)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        d = json.loads(r.stdout)
        codes = {i["code"] for i in d["issues"]}
        self.assertIn("GODOT3_HINT_COLOR", codes)
        self.assertIn("GODOT3_SCREEN_TEXTURE", codes)
        self.assertIn("SPATIAL_ALBEDO_IN_CANVAS_ITEM", codes)

    def test_no_pro_leakage(self) -> None:
        root = LITE.parent
        cli_src = LITE.read_text(encoding="utf-8")
        srv_src = (root / "godotpipe_lite_server.py").read_text(encoding="utf-8")
        for label, src in (("cli", cli_src), ("server", srv_src)):
            for banned in ("9slice", "spriteframes", "pbr_material", "audit_audio_loops", "search_scene_nodes", "subprocess", "Popen", "eval("):
                self.assertNotIn(banned, src, f"Pro-only or unsafe marker `{banned}` found in {label}")
        self.assertEqual({p.name for p in root.glob("*.py")}, {"godotpipe_lite.py", "godotpipe_lite_server.py"})

    def test_stdio_mcp_server_lifecycle_and_two_tools(self) -> None:
        srv_path = LITE.parent / "godotpipe_lite_server.py"
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "unittest", "version": "1.0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "godot_project_overview", "arguments": {"project_dir": str(self.proj)}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "godot_lint_tres_uids", "arguments": {"project_dir": str(self.proj)}}},
            {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "godot_generate_9slice_tres", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "godot_project_overview", "arguments": {"project_dir": str(self.proj / "does_not_exist")}}},
        ]
        payload = "\n".join(json.dumps(r) for r in requests) + "\n{broken json\n"
        proc = subprocess.run(
            [sys.executable, "-I", "-B", str(srv_path)],
            input=payload,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 8, f"Expected 8 replies (silent notification), got {len(lines)}: {lines}")
        replies = [json.loads(ln) for ln in lines]
        self.assertTrue(all(r.get("jsonrpc") == "2.0" for r in replies))
        self.assertIn("godot4-pipeline-mcp-lite", proc.stderr)

        by_id = {r["id"]: r for r in replies if r.get("id") is not None}
        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"], "godot4-pipeline-mcp-lite")
        self.assertEqual(by_id[1]["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(by_id[2]["result"], {})

        tools = by_id[3]["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["godot_project_overview", "godot_lint_tres_uids"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] is True for t in tools))

        ov = json.loads(by_id[4]["result"]["content"][0]["text"])
        self.assertTrue(ov["ok"])
        self.assertEqual(ov["project_meta"]["project_name"], "LiteFixture")
        self.assertEqual(ov["file_counts"]["gdshader"], 2)
        self.assertFalse(by_id[4]["result"]["isError"])

        lt = json.loads(by_id[5]["result"]["content"][0]["text"])
        self.assertTrue(lt["ok"])
        self.assertFalse(lt["clean"])
        codes = {f["code"] for f in lt["findings"]}
        self.assertIn("SUSPICIOUS_OR_INVALID_UID", codes)
        self.assertIn("MISSING_EXT_RESOURCE", codes)
        self.assertFalse(by_id[5]["result"]["isError"])

        self.assertEqual(by_id[6]["error"]["code"], -32601)
        self.assertTrue(by_id[7]["result"]["isError"])
        parse_errs = [r for r in replies if r.get("id") is None]
        self.assertEqual(parse_errs[0]["error"]["code"], -32700)


if __name__ == "__main__":
    unittest.main()
