#!/usr/bin/env python3

"""Build and inspect QRM&CI container images."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DISTRIBUTED = Path("apps/distributed")
COMMON_BAKE = DISTRIBUTED / "docker-bake.hcl"
ARTIFACT_ROOT = ROOT / "dist" / "artifacts"


def discover_components():
    """Discover supported distributed build components."""
    components = {
        "selector": [COMMON_BAKE],
    }

    worker_dir = ROOT / DISTRIBUTED / "worker"

    for bake_file in sorted(worker_dir.glob("*/docker-bake.hcl")):
        name = f"worker-{bake_file.parent.name}"
        components[name] = [
            COMMON_BAKE,
            bake_file.relative_to(ROOT),
        ]

    return components


def resolve_bake(component, bake_files):
    """Return the effective Bake definition for a component."""
    env = os.environ.copy()
    env.setdefault(
        "DOCKERFILE_DISTRIBUTED",
        str(DISTRIBUTED / "Dockerfile"),
    )

    command = ["docker", "buildx", "bake"]

    for bake_file in bake_files:
        command.extend(["-f", str(bake_file)])

    command.extend(["--print", component])

    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )

    return json.loads(result.stdout)


def git(*args):
    """Run Git in the source repository."""
    return subprocess.check_output(
        ["git", *args],
        cwd=ROOT,
        text=True,
    ).strip()


def cmake_project_version(path):
    """Read the declared version of a CMake project."""
    match = re.search(
        r"^\s*VERSION\s+([0-9]+(?:\.[0-9]+)+)",
        (ROOT / path).read_text(),
        re.MULTILINE,
    )

    if not match:
        raise ValueError(f"Cannot determine project version: {path}")

    return match.group(1)


def source_metadata():
    """Collect project versions and source provenance."""
    project_version = cmake_project_version(Path("CMakeLists.txt"))
    application_version = cmake_project_version(
        DISTRIBUTED / "CMakeLists.txt"
    )

    revision = git("rev-parse", "HEAD")
    tags = git("tag", "--points-at", "HEAD").splitlines()

    release_tags = [
        tag for tag in tags
        if re.fullmatch(r"v\d+\.\d+\.\d+", tag)
    ]

    if len(release_tags) > 1:
        raise ValueError("Multiple release tags at HEAD")

    release_tag = release_tags[0] if release_tags else None

    if release_tag and release_tag != f"v{project_version}":
        raise ValueError(
            f"Release tag {release_tag} does not match "
            f"project version {project_version}"
        )

    return {
        "project_version": project_version,
        "application_version": application_version,
        "release_tag": release_tag,
        "source_revision": revision,
        "source_dirty": bool(git("status", "--porcelain")),
    }


def declared_dependencies():
    """Read declared dependency pins from CMake."""
    path = ROOT / "cmake/DependenciesVersion.cmake"

    pattern = (
        r'set\(\s*(\w+_(?:GIT_TAG|REPOSITORY))'
        r'\s+"([^"]+)"\s+CACHE\s+STRING\b'
    )

    return dict(sorted(re.findall(pattern, path.read_text())))


def build_metadata(component, bake_files):
    """Collect source and effective build metadata."""
    definition = resolve_bake(component, bake_files)

    targets = {}

    for name, target in definition["target"].items():
        targets[name] = {
            key: value
            for key, value in target.items()
            if key not in {"secret", "ssh"}
        }

    return {
        "schema_version": 2,
        "component": component,
        "source": source_metadata(),
        "declared_dependencies": declared_dependencies(),
        "build_targets": targets,
    }


def canonical_hash(value):
    """Calculate a SHA-256 hash of canonical JSON data."""
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def source_file_hashes(component, targets):
    """Hash relevant source and build files."""
    common_paths = [
        "scripts/build.py",
        "CMakeLists.txt",
        ".dockerignore",
        "cmake/",
        "include/",
        "src/",
        "tests/",
        "apps/standalone/",
        "apps/distributed/CMakeLists.txt",
        "apps/distributed/selector/main.cpp",
        "apps/distributed/worker/main.cpp",
    ]

    paths = set(common_paths)

    for target in targets.values():
        if "dockerfile" in target:
            paths.add(target["dockerfile"])

    files = subprocess.check_output(
        [
            "git", "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            *sorted(paths),
        ],
        cwd=ROOT,
    ).decode("utf-8").split("\0")

    hashes = {}

    for name in sorted(set(files) - {""}):
        path = ROOT / name

        if path.is_symlink():
            hashes[name] = canonical_hash({
                "symlink": os.readlink(path),
            })
        elif path.is_file():
            hashes[name] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
        elif not path.exists():
            hashes[name] = None
        else:
            raise ValueError(f"Unsupported build input: {name}")

    return hashes


def fingerprint_targets(targets):
    """Exclude output and authentication settings."""
    excluded = {
        "tags",
        "labels",
        "secret",
        "ssh",
        "output",
        "cache-from",
        "cache-to",
        "annotations",
    }

    return {
        name: {
            key: value
            for key, value in target.items()
            if key not in excluded
        }
        for name, target in targets.items()
    }


def add_fingerprint(metadata):
    """Calculate component identity and automatic image tag."""
    source = metadata["source"]

    inputs = {
        "schema_version": 2,
        "component": metadata["component"],
        "project_version": source["project_version"],
        "application_version": source["application_version"],
        "declared_dependencies": metadata["declared_dependencies"],
        "build_targets": fingerprint_targets(
            metadata["build_targets"]
        ),
        "source_files": source_file_hashes(
            metadata["component"],
            metadata["build_targets"],
        ),
    }

    fingerprint = canonical_hash(inputs)

    development = (
        source["release_tag"] is None
        or source["source_dirty"]
    )

    version = source["project_version"]

    if development:
        version += "-dev"

    metadata["fingerprint_inputs"] = inputs
    metadata["build_fingerprint"] = fingerprint
    metadata["image_tag"] = f"{version}-{fingerprint[:12]}"

    return metadata



def image_reference(metadata):
    """Derive the versioned image reference."""
    component = metadata["component"]
    tags = metadata["build_targets"][component].get("tags", [])

    if len(tags) != 1:
        raise ValueError(
            f"Expected exactly one image tag for {component}"
        )

    repository = tags[0].rsplit(":", 1)[0]
    return f"{repository}:{metadata['image_tag']}"


def image_exists(reference):
    """Check whether an image exists in the local image store."""
    result = subprocess.run(
        ["docker", "image", "ls", "--quiet",
         "--filter", f"reference={reference}"],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )

    return bool(result.stdout.strip())


def artifact_directory(metadata):
    """Return the local metadata directory for a versioned artifact."""
    return (
        ARTIFACT_ROOT
        / metadata["component"]
        / metadata["image_tag"]
    )


def check_artifact_destination(metadata):
    """Protect existing artifact metadata against overwriting."""
    destination = artifact_directory(metadata)

    if destination.exists():
        raise ValueError(
            f"Artifact metadata already exists: {destination}. "
            "Refusing to overwrite it."
        )


def inspect_image(reference):
    """Inspect the actual locally built image."""
    result = subprocess.check_output(
        ["docker", "image", "inspect", reference],
        text=True,
    )

    images = json.loads(result)

    if len(images) != 1:
        raise ValueError(
            f"Expected exactly one image for {reference}"
        )

    return images[0]


def write_artifact_metadata(metadata, reference, build_info):
    """Validate and publish metadata for the completed image."""
    image = inspect_image(reference)
    image_id = image["Id"]

    embedded = subprocess.check_output([
        "docker", "run", "--rm", "--network", "none",
        "--entrypoint", "cat", image_id,
        "/usr/local/share/qrmci/build-info.json",
    ])

    if embedded != build_info:
        raise ValueError(
            f"Embedded build metadata does not match: {reference}"
        )

    labels = image["Config"].get("Labels") or {}

    for name, value in image_labels(metadata).items():
        if labels.get(name) != value:
            raise ValueError(
                f"Image label mismatch: {reference}: {name}"
            )

    image_info = {
        "schema_version": 1,
        "component": metadata["component"],
        "image_tag": metadata["image_tag"],
        "build_fingerprint": metadata["build_fingerprint"],
        "image_reference": reference,
        "image_id": image_id,
        "repo_digests": sorted(image.get("RepoDigests") or []),
        "os": image["Os"],
        "architecture": image["Architecture"],
        "variant": image.get("Variant"),
        "size_bytes": image["Size"],
        "image_created": image["Created"],
        "build_info_sha256": hashlib.sha256(
            build_info
        ).hexdigest(),
    }

    destination = artifact_directory(metadata)
    destination.parent.mkdir(parents=True, exist_ok=True)

    # Reserve the destination without overwriting existing metadata.
    destination.mkdir(exist_ok=False)

    try:
        (destination / "build-info.json").write_bytes(build_info)

        (destination / "image-info.json").write_text(
            json.dumps(image_info, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError:
        # Remove incomplete metadata written by this invocation.
        for name in ("build-info.json", "image-info.json"):
            (destination / name).unlink(missing_ok=True)
        destination.rmdir()
        raise

    print(f"Artifact metadata: {destination}", flush=True)


def image_labels(metadata):
    """Generate OCI and QRM&CI provenance labels."""
    source = metadata["source"]

    labels = {
        "org.opencontainers.image.title": metadata["component"],
        "org.opencontainers.image.description":
            f'QRM&CI distributed component: {metadata["component"]}',
        "org.opencontainers.image.created": metadata["build_created"],
        "org.opencontainers.image.version": metadata["image_tag"],
        "org.opencontainers.image.revision": source["source_revision"],
        "org.opencontainers.image.source":
            "https://github.com/Munich-Quantum-Software-Stack/QRM-and-CI",
        "org.mqss.qrmci.build.fingerprint":
            metadata["build_fingerprint"],
        "org.mqss.qrmci.source.dirty":
            str(source["source_dirty"]).lower(),
    }

    if source["release_tag"]:
        labels["org.opencontainers.image.ref.name"] = (
            source["release_tag"]
        )

    return labels


def build_component(metadata, bake_files):
    """Build and load a versioned component image."""
    component = metadata["component"]
    reference = image_reference(metadata)

    check_artifact_destination(metadata)

    if image_exists(reference):
        raise ValueError(
            f"Image already exists: {reference}. "
            "Refusing to overwrite it."
        )

    env = os.environ.copy()
    env.setdefault(
        "DOCKERFILE_DISTRIBUTED",
        str(DISTRIBUTED / "Dockerfile"),
    )

    command = ["docker", "buildx", "bake"]

    for bake_file in bake_files:
        command.extend(["-f", str(bake_file)])

    runtime_target = metadata["build_targets"][component]["target"]
    versioned_target = f"{runtime_target}-versioned"

    metadata["build_created"] = datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds").replace("+00:00", "Z")

    with tempfile.TemporaryDirectory(
        prefix="qrmci-build-metadata-"
    ) as directory:
        metadata_file = Path(directory) / "build-info.json"

        metadata_file.write_text(
            json.dumps(metadata, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

        build_info = metadata_file.read_bytes()

        command.extend([
            "--set", f"{component}.tags={reference}",
            "--set", f"{component}.output=type=docker",
            "--set", f"{component}.target={versioned_target}",
            "--set",
            f"{component}.contexts.build-metadata={directory}",
        ])

        for name, value in image_labels(metadata).items():
            command.extend([
                "--set", f"{component}.labels.{name}={value}",
            ])

        command.extend([
            "--progress=plain",
            component,
        ])

        print(f"Building {reference}", flush=True)

        subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            check=True,
        )

    if not image_exists(reference):
        raise ValueError(
            f"Expected image was not created: {reference}"
        )

    write_artifact_metadata(metadata, reference, build_info)

    print(f"Successfully built {reference}", flush=True)


def main():
    components = discover_components()

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser(
        "list",
        help="List available build components",
    )

    info = commands.add_parser(
        "info",
        help="Show source and build metadata",
    )
    info.add_argument("component", choices=sorted(components))

    build = commands.add_parser(
        "build",
        help="Build versioned component images",
    )

    selection = build.add_mutually_exclusive_group(required=True)

    selection.add_argument(
        "component",
        nargs="?",
        choices=sorted(components),
    )

    selection.add_argument(
        "--all",
        action="store_true",
        help="Build all supported components",
    )

    args = parser.parse_args()

    if args.command == "list":
        for component in components:
            print(component)

    elif args.command == "info":
        metadata = build_metadata(
            args.component,
            components[args.component],
        )
        metadata = add_fingerprint(metadata)
        print(json.dumps(metadata, indent=2, sort_keys=True))

    elif args.command == "build":
        selected = list(components) if args.all else [args.component]

        builds = [
            (
                add_fingerprint(
                    build_metadata(component, components[component])
                ),
                components[component],
            )
            for component in selected
        ]

        # Check all requested images before starting any build.
        for metadata, _ in builds:
            check_artifact_destination(metadata)
            reference = image_reference(metadata)

            if image_exists(reference):
                raise ValueError(
                    f"Image already exists: {reference}. "
                    "Refusing to overwrite it."
                )

        for metadata, bake_files in builds:
            build_component(metadata, bake_files)


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
