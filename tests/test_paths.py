"""Unit tests for worktree-safe sibling repository path resolution."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.paths import ENV_VAR_MAP, get_repo_path, z_butt_dir


class TestRepoPaths(unittest.TestCase):
    def test_env_var_override_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = tmp_path / "keycap_generators"
            junction = root / "repos" / "sculpt-keycaps"
            junction.mkdir(parents=True)

            env_target = tmp_path / "custom_sculpt"
            env_target.mkdir()

            with mock.patch.dict(os.environ, {ENV_VAR_MAP["sculpt-keycaps"]: str(env_target)}):
                resolved = get_repo_path("sculpt-keycaps", root_dir=root)
                self.assertEqual(resolved, env_target.resolve())

    def test_env_var_missing_target_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does_not_exist"
            with mock.patch.dict(
                os.environ, {ENV_VAR_MAP["keycap_playground_web"]: str(missing)}
            ):
                with self.assertRaises(FileNotFoundError):
                    get_repo_path("keycap_playground_web")

    def test_junction_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = tmp_path / "keycap_generators"
            junction = root / "repos" / "keycap_playground_web"
            junction.mkdir(parents=True)
            sibling = tmp_path / "keycap_playground_web"
            sibling.mkdir()

            with mock.patch.dict(os.environ, {}, clear=True):
                resolved = get_repo_path("keycap_playground_web", root_dir=root)
                self.assertEqual(resolved, junction)

    def test_sibling_fallback_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            root = tmp_path / "keycap_generators"
            root.mkdir()
            sibling = tmp_path / "sculpt-keycaps"
            sibling.mkdir()

            with mock.patch.dict(os.environ, {}, clear=True):
                resolved = get_repo_path("sculpt-keycaps", root_dir=root)
                self.assertEqual(resolved, sibling)

    def test_missing_repo_raises_file_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "keycap_generators"
            root.mkdir()

            with mock.patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(FileNotFoundError):
                    get_repo_path("sculpt-keycaps", root_dir=root)

    def test_z_butt_env_var_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_target = Path(tmp) / "custom_z_butt"
            env_target.mkdir()

            with mock.patch.dict(os.environ, {ENV_VAR_MAP["z-butt"]: str(env_target)}):
                self.assertEqual(z_butt_dir(), env_target.resolve())


if __name__ == "__main__":
    unittest.main()
