import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".github" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import images


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.repos = ["docker.io/user/image", "ghcr.io/user/image"]
        self.refs = {f"{repo}:{tag}": digest for repo in self.repos
                     for tag, digest in [("v2", "lite"), ("latest", "lite"),
                                         ("v2-tun", "tun"), ("tun", "tun")]}

    def plan(self, promote=True):
        with patch.object(images, "inspect", side_effect=self.refs.get):
            return images.plan(self.repos, "v2", promote)

    def test_complete_images_need_no_build(self):
        self.assertEqual(self.plan(), ([], [], []))

    def test_only_missing_variant_is_built(self):
        for repo in self.repos:
            del self.refs[f"{repo}:v2-tun"]
        self.assertEqual(self.plan(), (["tun"], [], []))

    def test_repair_mirror_before_promotion(self):
        del self.refs["ghcr.io/user/image:v2"]
        self.refs["ghcr.io/user/image:latest"] = "old"
        actions = self.plan()
        self.assertEqual(actions, ([], [("docker.io/user/image", "lite", "ghcr.io/user/image:v2")],
                                   [("ghcr.io/user/image", "lite", "ghcr.io/user/image:latest")]))
        with patch.object(images, "inspect", return_value="wrong"), patch("subprocess.run") as run:
            with self.assertRaises(RuntimeError):
                images.sync(*actions)
            self.assertEqual(run.call_count, 1)

    def test_historical_version_preserves_aliases(self):
        self.refs["ghcr.io/user/image:latest"] = "new"
        self.assertEqual(self.plan(False), ([], [], []))

    def test_conflicting_digests_stop_promotion(self):
        self.refs["ghcr.io/user/image:v2"] = "wrong"
        with self.assertRaises(RuntimeError):
            self.plan()

    def inspect_platforms(self, platforms):
        manifests = [{"platform": dict(zip(("os", "architecture", "variant"), name.split("/")))}
                     for name in platforms]
        data = json.dumps({"digest": "sha256:abc", "manifests": manifests})
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout=data)):
            return images.inspect("ghcr.io/user/image:v2")

    def test_arm64_default_variant(self):
        others = images.PLATFORMS - {"linux/arm64"}
        for arm64 in ("linux/arm64", "linux/arm64/v8"):
            with self.subTest(arm64=arm64):
                self.assertEqual(self.inspect_platforms(others | {arm64, "unknown/unknown"}),
                                 "sha256:abc")

    def test_missing_platforms_are_still_rejected(self):
        for missing in images.PLATFORMS:
            with self.subTest(missing=missing):
                platforms = (images.PLATFORMS - {missing}) | {"linux/arm64/v9", "linux/arm/v8"}
                self.assertIsNone(self.inspect_platforms(platforms))

    def test_registry_error_is_not_a_missing_tag(self):
        ref = "ghcr.io/user/image:v2"
        with patch("subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 1, stderr=f"ERROR: {ref}: not found")
            self.assertIsNone(images.inspect(ref))
            run.return_value = subprocess.CompletedProcess([], 1, stderr="429 Too Many Requests")
            with self.assertRaises(RuntimeError):
                images.inspect(ref)

    def test_bake_targets_share_one_cache_writer_and_platforms(self):
        env = dict(os.environ, CACHE_WRITER="lite", IMAGE_TAG="v2", USQUE_REF="v2")
        data = subprocess.check_output(["docker", "buildx", "bake", "--print"], env=env, cwd=ROOT)
        targets = json.loads(data)["target"]
        for name in ["lite", "tun"]:
            target = targets[name]
            self.assertEqual(set(target["platforms"]), images.PLATFORMS)
            self.assertEqual(target["args"]["BUILD_VARIANT"], name)
            self.assertEqual(target["args"]["USQUE_REF"], "v2")
            self.assertEqual(target["cache-from"][0]["scope"], "usque")
        self.assertEqual(targets["lite"]["cache-to"][0]["ignore-error"], "true")
        self.assertFalse(targets["tun"].get("cache-to"))

    def test_ref_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True)
            git("init", "-q", "-b", "main")
            git("-c", "user.name=CI", "-c", "user.email=ci@example.org",
                "commit", "-q", "--allow-empty", "-m", "test")
            for tag in ["v1.9.0", "v1.10.0", "v2.0.0-rc1"]:
                git("tag", tag)
            output = root / "outputs"
            for ref, expected in [("", ("v1.10.0", "v1.10.0", "true")),
                                  ("v1.9.0", ("v1.9.0", "v1.9.0", "false")),
                                  ("topic/foo", ("ref-topic-foo", "", "false"))]:
                output.write_text("")
                env = dict(os.environ, INPUT_REF=ref, UPSTREAM_REPO=directory, GITHUB_OUTPUT=str(output))
                subprocess.run(["bash", SCRIPTS / "source.sh", "resolve"], env=env, check=True)
                values = dict(line.split("=", 1) for line in output.read_text().splitlines())
                self.assertEqual((values["tag"], values["release"], values["promote"]), expected)
