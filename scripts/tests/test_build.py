"""Tests for the build-result handoff."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build


class BuildResultTests(unittest.TestCase):

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)
        self.manifest = self.root / "build-manifest.json"

        patcher = patch.object(
            build, "BUILD_MANIFEST", self.manifest
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.artifacts = [
            {
                "component": component,
                "image_reference": f"qrmci-distributed-{component}:test",
                "image_id": "sha256:" + digit * 64,
                "metadata_dir": (
                    self.root / "artifacts" / component / "test"
                ),
            }
            for component, digit in (
                ("selector", "a"),
                ("worker-lrz", "b"),
            )
        ]

        self.components = {
            artifact["component"]: []
            for artifact in self.artifacts
        }

    def run_build(self, args, results):
        with (
            patch("sys.argv", ["build.py", "build", *args]),
            patch.object(
                build, "discover_components",
                return_value=self.components,
            ),
            patch.object(
                build, "build_metadata",
                side_effect=lambda component, _: component,
            ),
            patch.object(
                build, "add_fingerprint",
                side_effect=lambda metadata: metadata,
            ),
            patch.object(build, "check_artifact_destination"),
            patch.object(build, "image_reference"),
            patch.object(
                build, "image_exists", return_value=False
            ),
            patch.object(
                build, "build_component", side_effect=results
            ) as run,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            build.main()
            return run.call_count

    def test_single_and_multiple_components(self):
        for count in (1, 2):
            with self.subTest(count=count):
                selected = self.artifacts[:count]

                self.assertEqual(
                    self.run_build(
                        [a["component"] for a in selected],
                        selected,
                    ),
                    count,
                )

                result = json.loads(self.manifest.read_text())

                self.assertEqual(result["schema_version"], 1)
                self.assertEqual(len(result["components"]), count)

                for expected in selected:
                    actual = result["components"][expected["component"]]

                    for field in ("image_reference", "image_id"):
                        self.assertEqual(actual[field], expected[field])

                    self.assertEqual(
                        (
                            self.manifest.parent / actual["metadata_dir"]
                        ).resolve(),
                        expected["metadata_dir"],
                    )

    def test_all_components(self):
        self.assertEqual(
            self.run_build(["--all"], self.artifacts), 2
        )

        result = json.loads(self.manifest.read_text())
        self.assertEqual(len(result["components"]), 2)

    def test_sequential_builds(self):
        for artifact in self.artifacts:
            self.run_build([artifact["component"]], [artifact])

        result = json.loads(self.manifest.read_text())

        self.assertEqual(
            set(result["components"]), set(self.components)
        )

        updated = {
            **self.artifacts[1],
            "image_reference": "qrmci-distributed-worker-lrz:updated",
            "image_id": "sha256:" + "c" * 64,
            "metadata_dir": (
                self.root / "artifacts" / "worker-lrz" / "updated"
            ),
        }

        self.run_build(["worker-lrz"], [updated])

        current = json.loads(self.manifest.read_text())["components"]

        self.assertEqual(
            current["selector"],
            result["components"]["selector"],
        )

        self.assertEqual(
            current["worker-lrz"]["image_id"],
            updated["image_id"],
        )

    def test_failed_build_has_no_result(self):
        with self.assertRaises(ValueError):
            self.run_build(
                ["--all"],
                [
                    self.artifacts[0],
                    ValueError("Build failed"),
                ],
            )

        self.assertFalse(self.manifest.exists())

    def test_failed_build_preserves_manifest(self):
        self.run_build(["selector"], [self.artifacts[0]])
        original = self.manifest.read_bytes()

        with self.assertRaises(ValueError):
            self.run_build(
                ["--all"],
                [
                    self.artifacts[0],
                    ValueError("Build failed"),
                ],
            )

        self.assertEqual(self.manifest.read_bytes(), original)

    def test_invalid_selection(self):
        for args in (
            [],
            ["--all", "selector"],
            ["unknown"],
            ["selector", "selector"],
        ):
            with self.subTest(args=args):
                with self.assertRaises(SystemExit) as exc:
                    self.run_build(args, [])

                self.assertEqual(exc.exception.code, 2)

        self.assertFalse(self.manifest.exists())

    def test_invalid_manifest_is_preserved(self):
        self.manifest.write_text("{}")

        with self.assertRaises(ValueError):
            self.run_build(["selector"], [self.artifacts[0]])

        self.assertEqual(self.manifest.read_text(), "{}")

    def test_remove_manifest(self):
        self.run_build(["selector"], [self.artifacts[0]])

        directory = self.artifacts[0]["metadata_dir"]
        directory.mkdir(parents=True)
        record = directory / "image-info.json"
        record.write_text("{}")

        with (
            patch("sys.argv", ["build.py", "remove-manifest"]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            build.main()
            build.main()

        self.assertFalse(self.manifest.exists())
        self.assertTrue(record.is_file())


if __name__ == "__main__":
    unittest.main()
