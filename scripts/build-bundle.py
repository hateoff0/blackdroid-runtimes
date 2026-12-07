#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build blackdroid runtime bundles from a verified Waydroid tree.

The tree must be the applied patch-set tree, either:

  * a clean tree written by ``rebuild.sh --tree DIR`` together with
    ``--set patches/<version>``; the marker ``patches.json`` is generated
    from ``set.toml``; or
  * a tree that already contains ``patches.json`` (for example the
    ``waydroid/`` directory extracted from a published bundle).

Both forms are checked against the recorded tree hash before anything is
copied. An nvidia bundle also needs ``--host``: the waydroid-nvidia payload
built by ``scripts/prepare-host.py``. The output matches the bundle contract
in docs/bundle-format.md.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from datetime import datetime, timezone
from pathlib import Path

IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")
ENTRY = "waydroid/waydroid.py"
PYTHON = "/usr/bin/python3"
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

FAMILIES = {
    "mesa": {
        "modes": ["M"],
        "capabilities": ["multi-instance", "mesa"],
        "image_vendor": "official-a13",
    },
    "nvidia": {
        "modes": ["A", "B", "C", "D", "E", "F", "G"],
        "capabilities": ["multi-instance", "nvidia-prolapse", "glibc-shim", "venus"],
        "image_vendor": "nvidia-a13|official-a13",
    },
}


class BuildError(Exception):
    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message)
        self.hint = hint


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def toml_value(value) -> str:
    """JSON strings, numbers, booleans and arrays are valid TOML."""
    if isinstance(value, dict):
        inner = ", ".join(
            f"{json.dumps(str(k), ensure_ascii=False)} = {toml_value(v)}"
            for k, v in value.items()
        )
        return "{" + inner + "}"
    return json.dumps(value, ensure_ascii=False)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_bundle_meta(set_dir: Path) -> dict:
    path = set_dir / "bundle.toml"
    if not path.is_file():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise BuildError(f"{path}: schema_version is not 1")
    if "installed_at" in data and not TIMESTAMP.match(str(data["installed_at"])):
        raise BuildError(f"{path}: installed_at is not YYYY-MM-DDTHH:MM:SSZ")
    expected = data.get("bundle_sha256")
    values = expected.values() if isinstance(expected, dict) else [expected]
    for value in values:
        if value is not None and not re.fullmatch(r"[0-9a-f]{64}", str(value)):
            raise BuildError(f"{path}: bundle_sha256 is not a sha256")
    if isinstance(expected, dict) and set(expected) - set(FAMILIES):
        raise BuildError(f"{path}: bundle_sha256 names an unknown family")
    return data


def load_set(set_dir: Path) -> dict:
    path = set_dir / "set.toml"
    if not path.is_file():
        raise BuildError(f"no {path}")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 3:
        raise BuildError(f"{path}: schema_version is not 3")
    for key in ("name", "release", "waydroid_version", "base", "precondition",
                "series", "tree", "squashed"):
        if key not in data:
            raise BuildError(f"{path}: missing {key}")
    if not SEMVER.match(str(data["release"])):
        raise BuildError(f"{path}: release is not X.Y.Z")
    features = {}
    for item in data["series"]:
        feature = item.get("feature")
        if not isinstance(feature, str) or not feature:
            raise BuildError(f"{path}: series entry has no feature")
        if feature in features:
            raise BuildError(f"{path}: duplicate feature {feature}")
        features[feature] = int(item.get("feature_version", 1))
    precondition = set_dir / data["precondition"]
    if not precondition.is_file():
        raise BuildError(f"missing precondition {precondition}")
    return {
        "set": data["name"],
        "release": data["release"],
        "waydroid_version": data["waydroid_version"],
        "base": data["base"],
        "tree": data["tree"],
        "features": features,
        "precondition_sha256": sha256(precondition),
        "source": data.get("source"),
        "wdn_version": data.get("wdn_version"),
    }


def load_marker(tree: Path) -> dict:
    path = tree / "patches.json"
    if not path.is_file():
        raise BuildError(
            f"{tree} has no patches.json",
            hint="pass --set patches/<version> to generate it from set.toml",
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise BuildError(f"cannot read {path}: {exc}") from exc
    for key in ("schema_version", "set", "release", "waydroid_version", "base",
                "tree", "features", "precondition_sha256", "installed_at"):
        if key not in data:
            raise BuildError(f"{path} has no {key}")
    if data["schema_version"] != 1:
        raise BuildError(f"{path}: schema_version is not 1")
    return data


def marker_from_set(meta: dict, installed_at: str) -> dict:
    marker = {
        "schema_version": 1,
        "set": meta["set"],
        "release": meta["release"],
        "waydroid_version": meta["waydroid_version"],
        "base": meta["base"],
        "tree": meta["tree"],
        "features": meta["features"],
        "precondition_sha256": meta["precondition_sha256"],
        "source": meta["source"],
        "installed_at": installed_at,
    }
    if meta.get("wdn_version"):
        marker["wdn_version"] = meta["wdn_version"]
    return marker


def tree_hash(tree: Path) -> str:
    """Hash the tree as git would, excluding generated files and the marker."""
    with tempfile.TemporaryDirectory(prefix="blackdroid-tree-") as tmp:
        git_dir = Path(tmp) / ".git"
        subprocess.run(["git", "init", "--quiet", tmp], check=True)
        (git_dir / "info" / "exclude").write_text(
            "patches.json\n.git/\n__pycache__/\n*.pyc\n", encoding="utf-8"
        )
        env = os.environ.copy()
        env["GIT_DIR"] = str(git_dir)
        env["GIT_WORK_TREE"] = str(tree)
        added = subprocess.run(
            ["git", "add", "-A"], cwd=tree, env=env,
            capture_output=True, text=True,
        )
        if added.returncode != 0:
            raise BuildError(f"cannot hash {tree}: {added.stderr.strip()}")
        written = subprocess.run(
            ["git", "write-tree"], cwd=tree, env=env,
            capture_output=True, text=True,
        )
        if written.returncode != 0:
            raise BuildError(f"cannot hash {tree}: {written.stderr.strip()}")
        return written.stdout.strip()


def check_tree(tree: Path, expected: str, source: str) -> None:
    if not tree.is_dir():
        raise BuildError(f"{tree} is not a directory")
    got = tree_hash(tree)
    if got != expected:
        raise BuildError(
            f"{source}: tree is {got}, expected {expected}",
            hint="build the tree with rebuild.sh --tree or extract a published bundle",
        )


def copy_payload(tree: Path, payload: Path) -> None:
    shutil.copytree(tree, payload, ignore=IGNORE, symlinks=True)


def write_sums(bundle: Path) -> str:
    lines = []
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink():
            raise BuildError(f"{path}: symlinks are not allowed in a bundle")
        if path.is_file():
            lines.append(f"{sha256(path)}  {path.relative_to(bundle)}\n")
    (bundle / "SHA256SUMS").write_text("".join(lines), encoding="utf-8")
    return sha256(bundle / "SHA256SUMS")


def write_manifest(bundle: Path, meta: dict, family: str, bundle_sha256: str) -> None:
    spec = FAMILIES[family]
    bundle_id = f"blackdroid-{family}-{meta['release']}"
    lines = [
        "schema_version = 2",
        f"id = {toml_value(bundle_id)}",
        f"family = {toml_value(family)}",
        f"waydroid_version = {toml_value(meta['waydroid_version'])}",
        f"base = {toml_value(meta['base'])}",
        f"entry = {toml_value(ENTRY)}",
        f"python = {toml_value(PYTHON)}",
        f"bundle_sha256 = {toml_value(bundle_sha256)}",
        f"modes = {toml_value(spec['modes'])}",
        f"capabilities = {toml_value(spec['capabilities'])}",
        f"images = {toml_value({'system': 'official-a13', 'vendor': spec['image_vendor']})}",
        "",
        "[patch_set]",
        f"name = {toml_value(meta['set'])}",
        f"tree = {toml_value(meta['tree'])}",
        f"features = {toml_value(meta['features'])}",
    ]
    if family == "nvidia":
        version = meta.get("wdn_version")
        precondition = meta.get("precondition_sha256")
        if not version or not precondition:
            raise BuildError("an nvidia bundle needs wdn_version and precondition_sha256")
        lines += [
            "",
            "[wdn]",
            f"version = {toml_value(version)}",
            f"precondition_sha256 = {toml_value(precondition)}",
        ]
    (bundle / "runtime.toml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def verify_bundle(bundle: Path, manifest: dict) -> None:
    sums_path = bundle / "SHA256SUMS"
    listed = set()
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            digest, name = line.split(None, 1)
        except ValueError as exc:
            raise BuildError(f"bad line in {sums_path}: {line!r}") from exc
        name = name.lstrip("*")
        if name.startswith("/") or ".." in Path(name).parts:
            raise BuildError(f"{sums_path}: unsafe path {name!r}")
        path = bundle / name
        if path.is_symlink() or not path.is_file():
            raise BuildError(f"{sums_path}: {name} is not a regular file")
        if sha256(path) != digest:
            raise BuildError(f"{sums_path}: sha256 mismatch for {name}")
        listed.add(name)
    if sha256(sums_path) != manifest["bundle_sha256"]:
        raise BuildError(f"{bundle}: bundle_sha256 does not match SHA256SUMS")
    for path in bundle.rglob("*"):
        if path.is_symlink():
            raise BuildError(f"{bundle}: symlink {path} is not allowed")
        if path.is_file():
            name = str(path.relative_to(bundle))
            if name not in ("runtime.toml", "SHA256SUMS") and name not in listed:
                raise BuildError(f"{bundle}: {name} is not covered by SHA256SUMS")
    if not (bundle / manifest["entry"]).is_file():
        raise BuildError(f"{bundle}: entry {manifest['entry']} is missing")


def write_archive(bundle: Path, archive: Path) -> tuple[int, str]:
    if archive.exists():
        archive.unlink()
    with archive.open("wb") as raw:
        with gzip.GzipFile(
            filename=archive.name, mode="wb", compresslevel=9, mtime=0, fileobj=raw
        ) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as tar:
                for path in sorted(bundle.rglob("*")):
                    if path.is_symlink():
                        raise BuildError(f"{path}: symlinks are not allowed in a bundle")
                    info = tar.gettarinfo(
                        str(path), arcname=str(path.relative_to(bundle))
                    )
                    info.uid = 0
                    info.gid = 0
                    info.uname = ""
                    info.gname = ""
                    info.mtime = 0
                    if info.isfile():
                        with path.open("rb") as handle:
                            tar.addfile(info, handle)
                    else:
                        tar.addfile(info)
    return archive.stat().st_size, sha256(archive)


def write_catalog(out: Path, entries: list[dict]) -> None:
    lines = ["schema_version = 1", ""]
    for entry in entries:
        lines += [
            "[[runtimes]]",
            f"id = {toml_value(entry['id'])}",
            f"family = {toml_value(entry['family'])}",
            f"waydroid_version = {toml_value(entry['waydroid_version'])}",
            f"features = {toml_value(entry['features'])}",
            f"tree = {toml_value(entry['tree'])}",
            f"modes = {toml_value(entry['modes'])}",
            f"size = {entry['size']}",
            f"bundle_sha256 = {toml_value(entry['bundle_sha256'])}",
            f"archive = {toml_value(entry['archive'])}",
            f"archive_sha256 = {toml_value(entry['archive_sha256'])}",
            "",
        ]
    (out / "runtimes.toml").write_text("\n".join(lines), encoding="utf-8")


def build_family(
    tree: Path,
    out: Path,
    meta: dict,
    family: str,
    marker: dict,
    expected: str | None,
    write_marker: bool,
    host: Path | None,
) -> dict:
    spec = FAMILIES[family]
    bundle_id = f"blackdroid-{family}-{meta['release']}"
    bundle = out / "bundles" / bundle_id
    if bundle.exists():
        shutil.rmtree(bundle)
    payload = bundle / "waydroid"
    copy_payload(tree, payload)
    if family == "nvidia" and meta.get("wdn_version"):
        if host is None:
            raise BuildError(
                "an nvidia bundle needs --host with the waydroid-nvidia payload",
                hint="build it with scripts/prepare-host.py --out DIR",
            )
        version = (host / "VERSION").read_text(encoding="utf-8").strip()
        if version != meta.get("wdn_version"):
            raise BuildError(
                f"{host}: VERSION {version!r}, set.toml says {meta.get('wdn_version')!r}"
            )
        shutil.copytree(host, bundle / "host", ignore=IGNORE, symlinks=True)
    if write_marker:
        (payload / "patches.json").write_text(
            json.dumps(marker, indent=2) + "\n", encoding="utf-8"
        )
    bundle_sha = write_sums(bundle)
    write_manifest(bundle, meta, family, bundle_sha)
    manifest = tomllib.loads((bundle / "runtime.toml").read_text(encoding="utf-8"))
    verify_bundle(bundle, manifest)
    wanted = expected.get(family) if isinstance(expected, dict) else expected
    if wanted and bundle_sha != wanted:
        raise BuildError(
            f"{bundle}: bundle_sha256 {bundle_sha}, expected {wanted}",
            hint="the marker or payload differs from the recorded bundle",
        )
    archive = out / f"{bundle_id}.tar.gz"
    size, archive_sha = write_archive(bundle, archive)
    return {
        "id": bundle_id,
        "family": family,
        "waydroid_version": meta["waydroid_version"],
        "features": meta["features"],
        "tree": meta["tree"],
        "modes": spec["modes"],
        "size": size,
        "bundle_sha256": bundle_sha,
        "archive": archive.name,
        "archive_sha256": archive_sha,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build mesa and nvidia runtime bundles from a verified tree.",
    )
    parser.add_argument("--tree", required=True, help="applied Waydroid tree")
    parser.add_argument("--set", help="patch-set directory; generates patches.json")
    parser.add_argument("--host", help="waydroid-nvidia payload for the nvidia bundle")
    parser.add_argument("--installed-at", help="marker timestamp; defaults to bundle.toml")
    parser.add_argument("--out", default="dist", help="output directory (default: dist)")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    tree = Path(args.tree).resolve()
    out = Path(args.out).resolve()
    set_dir = Path(args.set).resolve() if args.set else None
    host = Path(args.host).resolve() if args.host else None

    try:
        bundle_meta = load_bundle_meta(set_dir) if set_dir else {}
        marker = None
        expected = bundle_meta.get("bundle_sha256")
        if set_dir:
            meta = load_set(set_dir)
            installed_at = args.installed_at or bundle_meta.get("installed_at")
            if not installed_at:
                epoch = os.environ.get("SOURCE_DATE_EPOCH")
                installed_at = (
                    datetime.fromtimestamp(int(epoch), timezone.utc).strftime(
                        "%Y-%m-%dT%H:%M:%SZ"
                    )
                    if epoch
                    else utc_now()
                )
            if not TIMESTAMP.match(installed_at):
                raise BuildError("installed_at must be YYYY-MM-DDTHH:MM:SSZ")
            if bundle_meta.get("installed_at") and installed_at != bundle_meta["installed_at"]:
                raise BuildError(
                    f"bundle.toml pins installed_at {bundle_meta['installed_at']}",
                    hint="omit --installed-at or update bundle.toml",
                )
            check_tree(tree, meta["tree"], "set.toml")
            marker = marker_from_set(meta, installed_at)
        else:
            if args.installed_at:
                raise BuildError("--installed-at needs --set")
            marker = load_marker(tree)
            meta = {
                "set": marker["set"],
                "release": marker["release"],
                "waydroid_version": marker["waydroid_version"],
                "base": marker["base"],
                "tree": marker["tree"],
                "features": marker["features"],
                "precondition_sha256": marker["precondition_sha256"],
                "source": marker.get("source"),
                "wdn_version": marker.get("wdn_version"),
            }
            check_tree(tree, marker["tree"], "patches.json")

        out.mkdir(parents=True, exist_ok=True)
        entries = []
        for family in ("mesa", "nvidia"):
            entry = build_family(
                tree, out, meta, family, marker, expected, set_dir is not None, host
            )
            entries.append(entry)
            print(
                f"{entry['id']}: {entry['size']} bytes, "
                f"archive {entry['archive_sha256'][:12]}, "
                f"bundle {entry['bundle_sha256'][:12]}"
            )
        write_catalog(out, entries)
        print(f"catalog: {out / 'runtimes.toml'}")
        print(f"bundles: {out / 'bundles'}")
    except BuildError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        hint = getattr(exc, "hint", None)
        if hint:
            print(f"hint: {hint}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
