#!/usr/bin/env python3
"""Create and install a portable snapshot of the local Zephyr/ESP32 PlatformIO stack.

Only Python's standard library is required.  Run ``bundle`` on the qualified
machine, transfer the resulting ZIP, then run ``install`` on the destination.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

FORMAT = 1
COMPONENTS = (
    "platforms/espressif32",
    "packages/framework-zephyr",
    "packages/tool-zephyr-sdk",
    ".github/zephyr-esp32-provenance.json",
)
EXCLUDED_PARTS = {".git", ".cache", "__pycache__", ".pio", "artifacts", "evidence"}


def sha256_stream(stream) -> str:
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as stream:
        return sha256_stream(stream)


def platformio_home(value: str | None) -> Path:
    if value:
        return Path(value).expanduser().resolve()
    configured = os.environ.get("PLATFORMIO_CORE_DIR")
    return Path(configured).expanduser().resolve() if configured else (Path.home() / ".platformio").resolve()


def iter_component_files(root: Path):
    for component in COMPONENTS:
        source = root / Path(component)
        if not source.exists():
            if component.startswith(("platforms/", "packages/")):
                raise FileNotFoundError(f"Componente obligatorio ausente: {source}")
            continue
        candidates = [source] if source.is_file() else source.rglob("*")
        for path in candidates:
            if path.is_file() and not EXCLUDED_PARTS.intersection(path.relative_to(root).parts):
                yield path, path.relative_to(root).as_posix()


def bundle(args) -> None:
    root = platformio_home(args.platformio_home)
    output = Path(args.output).expanduser().resolve()
    if output.exists() and not args.force:
        raise FileExistsError(f"Ya existe {output}; use --force para reemplazarlo")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    if temporary.exists():
        temporary.unlink()
    files = list(iter_component_files(root))
    manifest = {
        "format": FORMAT,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "components": list(COMPONENTS),
        "files": {},
    }
    print(f"Empaquetando {len(files)} archivos desde {root} ...")
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=args.compression, allowZip64=True) as archive:
            for index, (source, relative) in enumerate(files, 1):
                digest = sha256_file(source)
                manifest["files"][relative] = {"sha256": digest, "size": source.stat().st_size}
                archive.write(source, f"payload/{relative}")
                if index % 1000 == 0:
                    print(f"  {index}/{len(files)}")
            archive.writestr("manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        os.replace(temporary, output)
    finally:
        if temporary.exists():
            temporary.unlink()
    print(f"Bundle creado: {output} ({output.stat().st_size / 1024**3:.2f} GiB)")


def load_manifest(archive: zipfile.ZipFile) -> dict:
    try:
        manifest = json.loads(archive.read("manifest.json"))
    except KeyError as exc:
        raise ValueError("El ZIP no contiene manifest.json") from exc
    if manifest.get("format") != FORMAT or not isinstance(manifest.get("files"), dict):
        raise ValueError("Formato de bundle no compatible")
    return manifest


def safe_relative(name: str) -> Path:
    pure = PurePosixPath(name)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        raise ValueError(f"Ruta insegura en bundle: {name}")
    return Path(*pure.parts)


def verify_archive(archive: zipfile.ZipFile, manifest: dict) -> None:
    expected = manifest["files"]
    payload_names = {name[8:] for name in archive.namelist() if name.startswith("payload/") and not name.endswith("/")}
    if payload_names != set(expected):
        raise ValueError("El contenido del ZIP no coincide con el manifest")
    for index, (relative, metadata) in enumerate(expected.items(), 1):
        safe_relative(relative)
        info = archive.getinfo(f"payload/{relative}")
        if info.file_size != metadata["size"]:
            raise ValueError(f"TamaÃƒÂ±o incorrecto: {relative}")
        with archive.open(info) as stream:
            if sha256_stream(stream) != metadata["sha256"]:
                raise ValueError(f"SHA-256 incorrecto: {relative}")
        if index % 1000 == 0:
            print(f"  verificados {index}/{len(expected)}")


def install(args) -> None:
    bundle_path = Path(args.bundle).expanduser().resolve()
    target = platformio_home(args.platformio_home)
    if not bundle_path.is_file():
        raise FileNotFoundError(bundle_path)
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(bundle_path) as archive:
        manifest = load_manifest(archive)
        print(f"Verificando {len(manifest['files'])} archivos ...")
        verify_archive(archive, manifest)
        if args.verify_only:
            print("Bundle vÃƒÂ¡lido; no se realizaron cambios.")
            return
        # Staging inside PLATFORMIO_CORE_DIR also keeps final moves on one volume.
        with tempfile.TemporaryDirectory(prefix=".zephyr-installer-stage-", dir=target) as temp_name:
            staging = Path(temp_name) / "payload"
            for relative in manifest["files"]:
                destination = staging / safe_relative(relative)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(f"payload/{relative}") as source, destination.open("wb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
            backup = target / ".zephyr-installer-backups" / time.strftime("%Y%m%d-%H%M%S")
            installed = []
            try:
                for component in manifest["components"]:
                    relative = safe_relative(component)
                    source = staging / relative
                    if not source.exists():
                        continue
                    destination = target / relative
                    if destination.exists():
                        saved = backup / relative
                        saved.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(destination), str(saved))
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(source), str(destination))
                    installed.append((destination, backup / relative))
            except Exception:
                for destination, saved in reversed(installed):
                    if destination.exists():
                        shutil.rmtree(destination) if destination.is_dir() else destination.unlink()
                    if saved.exists():
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(saved), str(destination))
                raise
    receipt = target / ".zephyr-installer-receipt.json"
    receipt.write_text(json.dumps({"bundle": str(bundle_path), "installed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "manifest": manifest}, indent=2) + "\n", encoding="utf-8")
    print(f"InstalaciÃƒÂ³n completada en {target}")
    if backup.exists():
        print(f"Copia de seguridad: {backup}")


def verify_install(args) -> None:
    target = platformio_home(args.platformio_home)
    receipt = target / ".zephyr-installer-receipt.json"
    data = json.loads(receipt.read_text(encoding="utf-8"))
    failures = []
    for relative, metadata in data["manifest"]["files"].items():
        path = target / safe_relative(relative)
        if not path.is_file() or path.stat().st_size != metadata["size"] or sha256_file(path) != metadata["sha256"]:
            failures.append(relative)
    if failures:
        raise ValueError(f"InstalaciÃƒÂ³n alterada o incompleta ({len(failures)} archivos); primero: {failures[0]}")
    print(f"InstalaciÃƒÂ³n verificada: {len(data['manifest']['files'])} archivos correctos.")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Instalador portable PlatformIO Zephyr/Espressif32")
    sub = result.add_subparsers(dest="command", required=True)
    create = sub.add_parser("bundle", help="crear un ZIP portable desde esta instalaciÃƒÂ³n")
    create.add_argument("output")
    create.add_argument("--platformio-home")
    create.add_argument("--compression", type=int, choices=range(0, 10), default=6)
    create.add_argument("--force", action="store_true")
    create.set_defaults(action=bundle)
    deploy = sub.add_parser("install", help="instalar un bundle con backup automÃƒÂ¡tico")
    deploy.add_argument("bundle")
    deploy.add_argument("--platformio-home")
    deploy.add_argument("--verify-only", action="store_true")
    deploy.set_defaults(action=install)
    check = sub.add_parser("verify", help="verificar la instalaciÃƒÂ³n contra su recibo")
    check.add_argument("--platformio-home")
    check.set_defaults(action=verify_install)
    return result


def main() -> int:
    try:
        args = parser().parse_args()
        args.action(args)
        return 0
    except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
