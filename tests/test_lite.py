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


if __name__ == "__main__":
    unittest.main()
