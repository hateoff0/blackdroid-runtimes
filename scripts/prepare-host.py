#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble the waydroid-nvidia host payload for an nvidia runtime bundle.

The runtime bundles carry the Waydroid tree; the NVIDIA modes also need
waydroid-nvidia's tools, guest files and vendor image. This script takes one
pinned waydroid-nvidia release, downloads the release assets (or uses a cache),
checks them against the pinned hashes, and writes the ``host/`` directory that
``build-bundle.py --host`` copies into an nvidia bundle:

  host/VERSION                              waydroid-nvidia release
  host/{virgl_test_server,virgl_render_server,libvirglrenderer.so.1}
  host/guest/                               guest stack, install-native.sh's list
  host/vendor/                              vendor image zip + its OTA channel
  host/native/                              tools + release bundle
                                            (install-native.sh's list, plus
                                            the private-root/install-only patch)

Only what the daemon runs is installed: the packaged wd-native helper and the
developer tools that never run from a bundle are left out.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

VERSION = "0.4.0"
TAG = "v0.4.0"
URL = "https://github.com/Shiro836/waydroid-nvidia"

ASSETS = {
    "host": (
        f"waydroid-nvidia-host-x86_64-{TAG}.tar.zst",
        "a228fc3dc20bb7740bcc3f5c08da11d2c60117e9bb66a637f13261d687362f5f",
    ),
    "guest-android": (
        f"waydroid-nvidia-guest-android-x86_64-{TAG}.tar.zst",
        "6c2546ef10b08ddfb2b97ee134a08baf20f06003550b78e70d6d21694c4fbb03",
    ),
    "guest-prebuilts": (
        f"waydroid-nvidia-guest-prebuilts-{TAG}.tar.zst",
        "afcd878dfe17f822205aa1803a47b71e198271f9dbec4a7c7e917ac56b746290",
    ),
    "native": (
        f"waydroid-nvidia-native-x86_64-{TAG}.tar.zst",
        "b6ee503c77518e2723258f0cb9c859a281f7082cae559adcca01cc603974c48a",
    ),
    "vendor": (
        f"waydroid-nvidia-vendor-x86_64-{TAG}.zip",
        "c489995c0f079f4202571ccc7913909536161b80c807c19723940a0920a8e56d",
    ),
    "vendor-ota": (
        f"waydroid-nvidia-vendor-ota-{TAG}.json",
        "24c2a1e6cc11987a2a9acc716f6a6c069d0399b24c64f25aa5d297cdc0655d79",
    ),
}
SOURCE = (
    f"waydroid-nvidia-{VERSION}.tar.gz",
    f"{URL}/archive/refs/tags/{TAG}.tar.gz",
    "97aba82ba3b77952d1ba65a060a00e631f92b0dbca93df0c729551195a1e635f",
)

# install-native.sh's list, minus dev/source-native and dev/driver-mode: the
# bundle runs install-only, never the host-waydroid activation path.
NATIVE_FILES = (
    "waydroid/nvidia_native.py",
    "packaging/native/release_gate.py",
    "packaging/native/vendor_image.py",
    "packaging/native/glibc_shim.py",
    "nvidia-prolapse/shim/tools/import-census.py",
    "nvidia-prolapse/shim/dispositions.tsv",
    "nvidia-prolapse/shim/dispositions-x86.tsv",
    "tools/driver_source.py",
)
GUEST_LIBS = (
    "vendor/lib/hw/vulkan.virtio.so",
    "vendor/lib/egl/libEGL_angle.so",
    "vendor/lib/egl/libGLESv1_CM_angle.so",
    "vendor/lib/egl/libGLESv2_angle.so",
    "vendor/lib64/hw/vulkan.virtio.so",
    "vendor/lib64/egl/libEGL_angle.so",
    "vendor/lib64/egl/libGLESv1_CM_angle.so",
    "vendor/lib64/egl/libGLESv2_angle.so",
    "vendor/lib64/libgbm_mesa_wrapper.so",
    "vendor/lib64/hw/hwcomposer.waydroid.so",
    "system/bin/surfaceflinger",
)


class BuildError(Exception):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(name: str, url: str, expected: str, directory: Path) -> Path:
    path = directory / name
    if path.is_file() and sha256(path) == expected:
        return path
    directory.mkdir(parents=True, exist_ok=True)
    print(f"download {name}")
    tmp = path.with_name(path.name + ".part")
    with urllib.request.urlopen(f"{url}/releases/download/{TAG}/{name}") as response, tmp.open("wb") as out:
        shutil.copyfileobj(response, out, 16 << 20)
    got = sha256(tmp)
    if got != expected:
        tmp.unlink()
        raise BuildError(f"{name}: sha256 {got}, expected {expected}")
    tmp.replace(path)
    return path


def extract_zstd(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    subprocess.run(["tar", "--zstd", "-xf", str(archive), "-C", str(destination)], check=True)


def download(assets: Path) -> dict[str, Path]:
    return {
        key: fetch(name, URL, digest, assets)
        for key, (name, digest) in ASSETS.items()
    }


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise BuildError(f"{path}: expected one {old!r}, found {text.count(old)}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def patch_host(root: Path) -> None:
    """Make the packaged tools read the private root and stop after installing.

    The daemon owns the cfg, the instances and their `upgrade -o`; the tools
    only gate the image and write the install record and the mode's cfg keys.
    """
    native = root / "native/waydroid/nvidia_native.py"
    replace(
        native,
        "# The host's NVIDIA libraries are found the way the dynamic loader finds them",
        '_ROOT = os.environ.get("WAYDROID_ROOT", "/var/lib/waydroid").rstrip("/") or "/var/lib/waydroid"\n'
        "\n"
        "# The host's NVIDIA libraries are found the way the dynamic loader finds them",
    )
    for old, new in (
        ('ANGLE_GUEST_ROOT = "/var/lib/waydroid/nv/guest"', 'ANGLE_GUEST_ROOT = _ROOT + "/nv/guest"'),
        (
            'ROOT_LINKS = {"nvidia-prolapse": "/var/lib/waydroid/nvidia-prolapse",\n'
            '              "glibc-shim": "/var/lib/waydroid/nvidia-glibc-shim"}',
            'ROOT_LINKS = {"nvidia-prolapse": _ROOT + "/nvidia-prolapse",\n'
            '              "glibc-shim": _ROOT + "/nvidia-glibc-shim"}',
        ),
        (
            'GLIBC_SHIM_STAGING = "/var/lib/waydroid/nvidia-glibc-shim-staging"',
            'GLIBC_SHIM_STAGING = _ROOT + "/nvidia-glibc-shim-staging"',
        ),
        (
            'RENAMED_MODES = {"rust-driver": ("nvidia-prolapse", "/var/lib/waydroid/nvidia-rust-driver")}',
            'RENAMED_MODES = {"rust-driver": ("nvidia-prolapse", _ROOT + "/nvidia-rust-driver")}',
        ),
        (
            'CFG_PATH = "/var/lib/waydroid/waydroid.cfg"',
            'CFG_PATH = os.environ.get("WAYDROID_CFG") or _ROOT + "/waydroid.cfg"',
        ),
        (
            'SOURCE_RM_BACKUPS = "/var/lib/waydroid/before-source-native-*"',
            'SOURCE_RM_BACKUPS = _ROOT + "/before-source-native-*"',
        ),
        (
            'VENDOR_IMAGE_STATE = "/var/lib/waydroid-nvidia/vendor-image"',
            'VENDOR_IMAGE_STATE = os.environ.get("WAYDROID_VENDOR_STATE") or _ROOT + "/nvidia/vendor-image"',
        ),
        (
            'IMAGES_PATH = "/var/lib/waydroid/images"',
            'IMAGES_PATH = os.environ.get("WAYDROID_IMAGES") or _ROOT + "/images"',
        ),
        (
            'PACKAGED_BUNDLE_RECORD = "/usr/lib/waydroid-nvidia/native/release/BUILD-RECORD.json"',
            'PACKAGED_BUNDLE_RECORD = os.environ.get("WAYDROID_WDN_PACKAGED_RECORD") or ""',
        ),
    ):
        replace(native, old, new)

    vendor = root / "native/packaging/native/vendor_image.py"
    replace(
        vendor,
        "CFG = Path('/var/lib/waydroid/waydroid.cfg')\nWORK = Path('/var/lib/waydroid')",
        "CFG = Path(os.environ.get('WAYDROID_CFG') or '/var/lib/waydroid/waydroid.cfg')\n"
        "WORK = Path(os.environ.get('WAYDROID_ROOT') or '/var/lib/waydroid')\n"
        "INSTALL_ONLY = os.environ.get('WAYDROID_WDN_INSTALL_ONLY') == '1'",
    )
    replace(
        vendor,
        "def write_json(path, data):\n    sn().write_atomic(path, json.dumps(data, indent=2) + '\\n')",
        "def write_atomic(path, text):\n    path = Path(path)\n"
        "    tmp = path.with_name(f'.{path.name}.tmp-{os.getpid()}')\n"
        "    with open(tmp, 'w') as f:\n        f.write(text)\n        f.flush()\n        os.fsync(f.fileno())\n"
        "    tmp.chmod(0o644)\n    os.replace(tmp, path)\n\n\n"
        "def write_json(path, data):\n    write_atomic(path, json.dumps(data, indent=2) + '\\n')",
    )
    replace(
        vendor,
        "    if os.geteuid() != 0:\n        raise RuntimeError('install needs root (sudo waydroid-nvidia-setup)')\n"
        "    container_stopped()\n"
        "    gate_mod, srcn, dmt = release_gate(), sn(), driver_mode_tool()",
        "    if os.geteuid() != 0:\n        raise RuntimeError('install needs root (sudo waydroid-nvidia-setup)')\n"
        "    if not INSTALL_ONLY:\n        container_stopped()\n"
        "    gate_mod = release_gate()\n"
        "    srcn = None if INSTALL_ONLY else sn()\n"
        "    dmt = None if INSTALL_ONLY else driver_mode_tool()",
    )
    replace(
        vendor,
        "    if srcn.OVERRIDE.exists():\n        shutil.copy2(srcn.OVERRIDE, backup / 'source-native.conf')",
        "    if srcn is not None and srcn.OVERRIDE.exists():\n        shutil.copy2(srcn.OVERRIDE, backup / 'source-native.conf')",
    )
    replace(
        vendor,
        "        cfg = dmt.switched(read_cfg(), 'nvidia-prolapse', gl, say=say, install='vendor-image')",
        "        cfg = read_cfg() if INSTALL_ONLY else dmt.switched(\n"
        "            read_cfg(), 'nvidia-prolapse', gl, say=say, install='vendor-image')",
    )
    replace(
        vendor,
        "        if dmt.identity(old_text) != dmt.identity(new_text) or not old or old['vendor_img']['sha256'] != image_sha:\n"
        "            srcn.invalidate_caches(backup)          # another driver: fresh HWUI/EGL shader caches\n"
        "        srcn.write_atomic(CFG, new_text)\n"
        "        subprocess.run([*srcn.waydroid_argv(), 'upgrade', '-o'], check=True)\n"
        "        srcn.OVERRIDE.parent.mkdir(parents=True, exist_ok=True)\n"
        "        srcn.write_atomic(srcn.OVERRIDE, srcn.render_override(None))\n"
        "        subprocess.run(['systemctl', 'daemon-reload'], check=True)\n"
        "        dmt.verify_active()",
        "        if srcn is not None and (dmt.identity(old_text) != dmt.identity(new_text) or not old or\n"
        "                                old['vendor_img']['sha256'] != image_sha):\n"
        "            srcn.invalidate_caches(backup)          # another driver: fresh HWUI/EGL shader caches\n"
        "        write_atomic(CFG, new_text)\n"
        "        if srcn is not None:\n"
        "            subprocess.run([*srcn.waydroid_argv(), 'upgrade', '-o'], check=True)\n"
        "            srcn.OVERRIDE.parent.mkdir(parents=True, exist_ok=True)\n"
        "            srcn.write_atomic(srcn.OVERRIDE, srcn.render_override(None))\n"
        "            subprocess.run(['systemctl', 'daemon-reload'], check=True)\n"
        "            dmt.verify_active()",
    )
    replace(
        vendor,
        "        if (backup / 'source-native.conf').exists():\n"
        "            shutil.copy2(backup / 'source-native.conf', srcn.OVERRIDE)\n"
        "        else:\n"
        "            srcn.OVERRIDE.unlink(missing_ok=True)\n"
        "        subprocess.run(['systemctl', 'daemon-reload'])\n"
        "        subprocess.run([*srcn.waydroid_argv(), 'upgrade', '-o'])",
        "        if srcn is not None:\n"
        "            if (backup / 'source-native.conf').exists():\n"
        "                shutil.copy2(backup / 'source-native.conf', srcn.OVERRIDE)\n"
        "            else:\n"
        "                srcn.OVERRIDE.unlink(missing_ok=True)\n"
        "            subprocess.run(['systemctl', 'daemon-reload'])\n"
        "            subprocess.run([*srcn.waydroid_argv(), 'upgrade', '-o'])",
    )
    replace(
        vendor,
        "        raise RuntimeError('restore-official needs root (sudo waydroid-nvidia-setup --restore-official-vendor)')\n"
        "    container_stopped()",
        "        raise RuntimeError('restore-official needs root (sudo waydroid-nvidia-setup --restore-official-vendor)')\n"
        "    if not INSTALL_ONLY:\n        container_stopped()",
    )
    replace(vendor, "        sn().write_atomic(CFG, render(cp))", "        write_atomic(CFG, render(cp))")

    glibc = root / "native/packaging/native/glibc_shim.py"
    replace(
        glibc,
        "def gate(bundle, root, closures, images=Path('/var/lib/waydroid/images'), log_root=Path('/var/lib/waydroid-nvidia')):",
        "def gate(bundle, root, closures, images=Path(native.IMAGES_PATH),\n"
        "         log_root=Path(os.environ.get('WAYDROID_WDN_LOG_ROOT') or native.VENDOR_IMAGE_STATE)):",
    )

    gate = root / "native/packaging/native/release_gate.py"
    replace(
        gate,
        "BUNDLE = Path('/usr/lib/waydroid-nvidia/native/release')\nLOG_ROOT = Path('/var/lib/waydroid-nvidia')",
        "BUNDLE = Path(os.environ.get('WAYDROID_WDN_BUNDLE_DIR') or REPO / 'release')\n"
        "LOG_ROOT = Path(os.environ.get('WAYDROID_WDN_LOG_ROOT') or '/var/lib/waydroid-nvidia')",
    )


def verify_release(release: Path) -> None:
    record = json.loads((release / "BUILD-RECORD.json").read_text())
    if record.get("format") != 2:
        raise BuildError(f"{release}/BUILD-RECORD.json is format {record.get('format')}, expected 2")
    have = {str(p.relative_to(release)) for top in ("payload", "gate") for p in (release / top).rglob("*") if p.is_file()}
    if have != set(record["files"]):
        raise BuildError(f"bundle files differ from BUILD-RECORD.json: {sorted(have ^ set(record['files']))[:5]}")
    bad = [name for name, digest in record["files"].items() if sha256(release / name) != digest]
    if bad:
        raise BuildError(f"{len(bad)} bundle files fail their sha256 (first {bad[0]})")
    shim = record.get("glibc_shim_files") or {}
    have_shim = {str(p.relative_to(release)) for p in (release / "glibc-shim").rglob("*") if p.is_file()}
    if have_shim != set(shim):
        raise BuildError(f"glibc-shim files differ from BUILD-RECORD.json: {sorted(have_shim ^ set(shim))[:5]}")
    bad = [name for name, digest in shim.items() if sha256(release / name) != digest]
    if bad:
        raise BuildError(f"{len(bad)} glibc-shim files fail their sha256 (first {bad[0]})")
    driver = record.get("driver_files") or {}
    have_driver = {str(p.relative_to(release)) for p in (release / "driver").rglob("*") if p.is_file()}
    if have_driver != set(driver):
        raise BuildError(f"driver files differ from BUILD-RECORD.json: {sorted(have_driver ^ set(driver))[:5]}")
    bad = [name for name, digest in driver.items() if sha256(release / name) != digest]
    if bad:
        raise BuildError(f"{len(bad)} driver files fail their sha256 (first {bad[0]})")


def install_tree(source: Path, destination: Path) -> None:
    for relative in NATIVE_FILES:
        src = source / relative
        if not src.is_file():
            raise BuildError(f"source tree has no {relative}")
        dst = destination / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        dst.chmod(0o755 if relative.endswith((".py", ".sh")) or relative.startswith("nvidia-prolapse/shim/tools/") else 0o644)


def build(arguments: argparse.Namespace) -> None:
    Path(arguments.cache).mkdir(parents=True, exist_ok=True)
    assets = download(Path(arguments.assets))
    out = Path(arguments.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    source_dir = Path(arguments.cache) / f"waydroid-nvidia-{VERSION}"
    if not source_dir.is_dir():
        archive = Path(arguments.cache) / SOURCE[0]
        if not archive.is_file() or sha256(archive) != SOURCE[2]:
            print(f"download {SOURCE[0]}")
            tmp = archive.with_name(archive.name + ".part")
            with urllib.request.urlopen(SOURCE[1]) as response, tmp.open("wb") as handle:
                shutil.copyfileobj(response, handle, 16 << 20)
            if sha256(tmp) != SOURCE[2]:
                tmp.unlink()
                raise BuildError(f"{SOURCE[0]} does not match its pinned hash")
            tmp.replace(archive)
        with tarfile.open(archive) as tar:
            tar.extractall(Path(arguments.cache), filter="data")
    if not source_dir.is_dir():
        raise BuildError(f"{source_dir} is missing after unpacking {SOURCE[0]}")

    with tempfile.TemporaryDirectory(prefix="blackdroid-wdn-") as temporary:
        temporary = Path(temporary)
        for key in ("host", "guest-android", "guest-prebuilts", "native"):
            extract_zstd(assets[key], temporary / key)
        host = temporary / "host"
        for name in ("virgl_test_server", "virgl_render_server", "libvirglrenderer.so.1"):
            shutil.copy2(host / name, out / name)
            (out / name).chmod(0o755)

        guest = out / "guest"
        for relative in GUEST_LIBS:
            source = temporary / ("guest-android" if relative.startswith(("vendor/", "system/")) else "guest-prebuilts") / relative
            if not source.is_file():
                source = temporary / "guest-prebuilts" / relative
            if not source.is_file():
                raise BuildError(f"guest asset has no {relative}")
            destination = guest / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            destination.chmod(0o755 if relative.startswith("system/bin/") else 0o644)

        native = out / "native"
        install_tree(source_dir, native)
        release = native / "release"
        release.mkdir(parents=True)
        subprocess.run(["tar", "--zstd", "-xf", str(assets["native"]), "-C", str(release)], check=True)
        verify_release(release)
        # driver_source.checkout(): a packaged install runs the gate against release/driver.
        (native / "PACKAGED").write_text(f"waydroid-nvidia packaged install {TAG}\n")
        (native / "PACKAGED").chmod(0o644)
        for path in release.rglob("*"):
            if path.is_dir():
                path.chmod(0o755)
            else:
                path.chmod(0o755 if path.parent.name == "bin" and path.parent.parent.name == "gate" else 0o644)
        for path in (release / "payload/odm/bin/hw").glob("*"):
            path.chmod(0o755)

        vendor = out / "vendor"
        vendor.mkdir()
        shutil.copy2(assets["vendor"], vendor / ASSETS["vendor"][0])
        shutil.copy2(assets["vendor-ota"], vendor / ASSETS["vendor-ota"][0])

    shutil.copy2(source_dir / "LICENSE", out / "LICENSE")
    shutil.copy2(source_dir / "THIRD_PARTY.md", out / "THIRD_PARTY.md")
    (out / "VERSION").write_text(VERSION + "\n")

    patch_host(out)
    out.chmod(0o755)
    for path in out.rglob("*"):
        rel = path.relative_to(out).as_posix()
        exec_ = path.is_file() and (
            path.suffix in (".py", ".sh")
            or rel.startswith(("guest/system/bin/", "native/release/gate/bin/", "native/release/payload/odm/bin/hw/"))
            or rel in ("virgl_test_server", "virgl_render_server", "libvirglrenderer.so.1")
        )
        path.chmod(0o755 if path.is_dir() or exec_ else 0o644)
    for file in [*out.glob("native/packaging/native/*.py"), out / "native/waydroid/nvidia_native.py"]:
        compile(file.read_text(encoding="utf-8"), str(file), "exec")
    print(f"waydroid-nvidia {VERSION}: wrote {out}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", required=True, help="host payload directory to write")
    parser.add_argument("--assets", default="dist/cache/wdn", help="release asset cache")
    parser.add_argument("--cache", default="dist/cache/wdn", help="source tarball cache")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    try:
        build(parse_args(argv))
    except (BuildError, OSError, subprocess.CalledProcessError) as error:
        print(f"prepare-host: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
