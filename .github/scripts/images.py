"""Plan versioned builds, repair mirrors, then promote verified manifests."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

PLATFORMS = {"linux/amd64", "linux/amd64/v2", "linux/amd64/v3",
             "linux/arm64", "linux/arm/v6", "linux/arm/v7"}
IMAGETOOLS = ["docker", "buildx", "imagetools"]


def inspect(ref):
    result = subprocess.run(IMAGETOOLS + ["inspect", "--format", "{{json .Manifest}}", ref],
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        # Do not interpret rate limiting, authentication or network errors as a missing tag.
        if result.stderr.strip().endswith(f"{ref}: not found"):
            return None
        raise RuntimeError(result.stderr.strip())
    index = json.loads(result.stdout)
    platforms = set()
    for manifest in index.get("manifests", []):
        p = manifest.get("platform", {})
        if not p.get("os") or not p.get("architecture"):
            continue
        platform = f"{p['os']}/{p['architecture']}"
        # ARM64 defaults to v8, which some registries include explicitly.
        variant = p.get("variant")
        if variant and not (platform == "linux/arm64" and variant == "v8"):
            platform += f"/{variant}"
        platforms.add(platform)
    if not PLATFORMS <= platforms:
        print(f"{ref} missing {sorted(PLATFORMS - platforms)}", file=sys.stderr)
        return None
    return index["digest"]


def plan(repos, tag, promote):
    variants = {"lite": (tag, "latest"), "tun": (tag + "-tun", "tun")}
    refs = [f"{repo}:{name}" for repo in repos for names in variants.values()
            for name in (names if promote else names[:1])]
    with ThreadPoolExecutor(max_workers=4) as pool:
        digests = dict(zip(refs, pool.map(inspect, refs)))

    builds, mirrors, aliases = [], [], []
    for target, (version, alias) in variants.items():
        valid = {repo: digests[f"{repo}:{version}"] for repo in repos
                 if digests[f"{repo}:{version}"]}
        if not valid:
            builds.append(target)
            continue
        if len(set(valid.values())) > 1:
            raise RuntimeError(f"{version} digest mismatch: {valid}. Rebuild manually.")
        source, digest = next(iter(valid.items()))
        for repo in repos:
            if repo not in valid:
                mirrors.append((source, digest, f"{repo}:{version}"))
            if promote and digests[f"{repo}:{alias}"] != digest:
                aliases.append((repo, digest, f"{repo}:{alias}"))
    return builds, mirrors, aliases


def sync(builds, mirrors, aliases):
    if builds:
        raise RuntimeError(f"Missing builds: {builds}")
    for repo, digest, dest in mirrors + aliases:
        subprocess.run(IMAGETOOLS + ["create", "--tag", dest, f"{repo}@{digest}"],
                       check=True, timeout=300)
        if inspect(dest) != digest:
            raise RuntimeError(f"Failed to verify {dest}")


if __name__ == "__main__":
    registries = [os.environ["DOCKER_IMAGE"], os.environ["GHCR_IMAGE"]]
    targets, copies, tags = plan(registries, os.environ["IMAGE_TAG"], os.environ["PROMOTE"] == "true")
    if sys.argv[1] == "plan":
        print(f"Build: {targets}, mirror: {copies}, promote: {tags}")
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("targets=" + ",".join(targets), file=output)
            print("repair=" + str(bool(copies or tags)).lower(), file=output)
    elif sys.argv[1] == "sync":
        sync(targets, copies, tags)
