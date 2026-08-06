# Copyright 2014-present PlatformIO <contact@platformio.org>
# SPDX-License-Identifier: Apache-2.0

"""Native Zephyr adapter for Espressif32.

Zephyr owns its generated headers, multi-stage links and final image. SCons
therefore schedules one hermetic CMake/Ninja action instead of reconstructing
Zephyr's codemodel target by target.
"""

import os
import shutil
import subprocess
import sys

from SCons.Script import Import

Import("env")

platform = env.PioPlatform()
board = env.BoardConfig()


def _require_file(path, description):
    if not path or not os.path.isfile(path):
        raise RuntimeError("Missing %s: %s" % (description, path or "<unset>"))
    return path


def _module_roots(framework_dir):
    roots = []
    pio_dir = os.path.join(framework_dir, "_pio")
    bare_module = os.path.join(pio_dir, "_bare_module")
    if os.path.isdir(bare_module):
        roots.append(bare_module)

    for current, _, files in os.walk(pio_dir):
        if "module.yml" not in files or os.path.basename(current) != "zephyr":
            continue
        module_root = os.path.normpath(os.path.dirname(current))
        relative_parts = os.path.relpath(module_root, pio_dir).split(os.sep)
        if "samples" in relative_parts or "tests" in relative_parts:
            continue
        roots.append(module_root)
    return sorted(set(os.path.normpath(path) for path in roots))


def _native_zephyr_build(target, source, env):
    build_env = env
    framework_dir = platform.get_package_dir("framework-zephyr")
    sdk_dir = build_env.GetProjectOption(
        "board_build.zephyr.sdk_dir",
        platform.get_package_dir("tool-zephyr-sdk"),
    )
    project_dir = build_env.subst("$PROJECT_DIR")
    build_dir = build_env.subst("$BUILD_DIR")
    app_dir = os.path.join(project_dir, "zephyr")
    flash_size_text = str(board.get("upload.flash_size", "")).upper()
    if not flash_size_text.endswith("MB") or not flash_size_text[:-2].isdigit():
        raise RuntimeError("Invalid board upload.flash_size for Zephyr: %s" % flash_size_text)
    flash_size_mb = int(flash_size_text[:-2])
    if flash_size_mb not in (1, 2, 4, 8, 16, 32, 64, 128):
        raise RuntimeError("Unsupported Zephyr flash size: %s" % flash_size_text)
    generated_overlay = os.path.join(build_dir, "platformio-flash.overlay")
    os.makedirs(build_dir, exist_ok=True)
    flash_offset = 0x1000 if board.get("build.mcu") == "esp32" else 0
    slot_offset = 0x10000
    boot_size = slot_offset - flash_offset
    slot_size = flash_size_mb * 1024 * 1024 - slot_offset
    with open(generated_overlay, "w", encoding="utf-8") as fp:
        fp.write(
            "&flash0 {\n"
            "  reg = <0x0 0x%x>;\n"
            "  /delete-node/ partitions;\n"
            "  partitions {\n"
            "    compatible = \"fixed-partitions\";\n"
            "    #address-cells = <1>;\n"
            "    #size-cells = <1>;\n"
            "    boot_partition: partition@%x {\n"
            "      label = \"mcuboot\";\n"
            "      reg = <0x%x 0x%x>;\n"
            "    };\n"
            "    slot0_partition: partition@10000 {\n"
            "      label = \"image-0\";\n"
            "      reg = <0x10000 0x%x>;\n"
            "    };\n"
            "  };\n"
            "};\n"
            % (
                flash_size_mb * 1024 * 1024,
                flash_offset,
                flash_offset,
                boot_size,
                slot_size,
            )
        )
    overlay_files = [generated_overlay]
    extra_conf_files = []
    psram_size_text = str(
        build_env.GetProjectOption("board_build.zephyr.psram_size", "")
    ).upper()
    psram_mode = str(
        build_env.GetProjectOption("board_build.zephyr.psram_mode", "")
    ).lower()
    if psram_size_text or psram_mode:
        if not psram_size_text.endswith("MB") or not psram_size_text[:-2].isdigit():
            raise RuntimeError("Invalid Zephyr PSRAM size: %s" % psram_size_text)
        psram_size_mb = int(psram_size_text[:-2])
        if psram_mode not in ("quad", "octal"):
            raise RuntimeError("Invalid Zephyr PSRAM mode: %s" % psram_mode)
        mcu = board.get("build.mcu")
        valid_psram = {
            "esp32": {"quad": (2, 4)},
            "esp32s2": {"quad": (2, 4)},
            "esp32s3": {"quad": (2, 4, 8), "octal": (8,)},
        }
        if psram_size_mb not in valid_psram.get(mcu, {}).get(psram_mode, ()):
            raise RuntimeError(
                "Unsupported Zephyr PSRAM class for %s: %s %s"
                % (mcu, psram_size_text, psram_mode)
            )
        psram_overlay = os.path.join(build_dir, "platformio-psram.overlay")
        with open(psram_overlay, "w", encoding="utf-8") as fp:
            fp.write("&psram0 {\n  size = <0x%x>;\n};\n" % (psram_size_mb * 1024 * 1024))
        psram_conf = os.path.join(build_dir, "platformio-psram.conf")
        with open(psram_conf, "w", encoding="utf-8") as fp:
            fp.write(
                "CONFIG_ESP_SPIRAM=y\n"
                "CONFIG_ESP_SPIRAM_MEMTEST=y\n"
                "CONFIG_ESP_SPIRAM_HEAP_SIZE=1048576\n"
                "CONFIG_SPIRAM_MODE_%s=y\n"
                % ("OCT" if psram_mode == "octal" else "QUAD")
            )
        overlay_files.append(psram_overlay)
        extra_conf_files.append(psram_conf)
    cmake = _require_file(
        os.path.join(platform.get_package_dir("tool-cmake") or "", "bin", "cmake.exe" if sys.platform.startswith("win") else "cmake"),
        "CMake",
    )
    zephyr_python = os.path.join(
        build_env.subst("$PROJECT_CORE_DIR"),
        "penv",
        ".zephyr-4.4.1",
        "Scripts" if sys.platform.startswith("win") else "bin",
        "python.exe" if sys.platform.startswith("win") else "python",
    )
    if not os.path.isfile(zephyr_python):
        zephyr_python = build_env.subst("$PYTHONEXE")
    zephyr_python = _require_file(zephyr_python, "Zephyr Python interpreter")
    ninja_name = "ninja.exe" if sys.platform.startswith("win") else "ninja"
    ninja = os.path.join(os.path.dirname(zephyr_python), ninja_name)
    if not os.path.isfile(ninja):
        ninja = os.path.join(platform.get_package_dir("tool-ninja") or "", ninja_name)
    ninja = _require_file(ninja, "Ninja")
    compiler_target = {
        "esp32": "xtensa-espressif_esp32_zephyr-elf",
        "esp32s2": "xtensa-espressif_esp32s2_zephyr-elf",
        "esp32s3": "xtensa-espressif_esp32s3_zephyr-elf",
        "esp32c3": "riscv64-zephyr-elf",
        "esp32c6": "riscv64-zephyr-elf",
    }.get(board.get("build.mcu"))
    if not compiler_target:
        raise RuntimeError("Unsupported Zephyr MCU: %s" % board.get("build.mcu"))
    sdk_compiler = _require_file(
        os.path.join(
            sdk_dir or "",
            "gnu",
            compiler_target,
            "bin",
            "%s-gcc%s" % (compiler_target, ".exe" if sys.platform.startswith("win") else ""),
        ),
        "Zephyr SDK Espressif toolchain",
    )
    del sdk_compiler

    modules = _module_roots(framework_dir)
    hal_dir = os.path.join(framework_dir, "_pio", "modules", "hal", "espressif")
    if hal_dir not in modules:
        raise RuntimeError("Pinned hal_espressif is not materialized in framework package")

    action_env = os.environ.copy()
    action_env.update(
        {
            "ZEPHYR_BASE": framework_dir,
            "ZEPHYR_SDK_INSTALL_DIR": sdk_dir,
            "ZEPHYR_TOOLCHAIN_VARIANT": "zephyr",
        }
    )
    action_env["PATH"] = os.pathsep.join(
        filter(
            None,
            (
                os.path.dirname(zephyr_python),
                os.path.dirname(ninja),
                platform.get_package_dir("tool-dtc"),
                action_env.get("PATH", ""),
            ),
        )
    )

    configure = [
        cmake,
        "-S", app_dir,
        "-B", build_dir,
        "-G", "Ninja",
        "-DBOARD=%s" % board.get("build.zephyr.variant"),
        "-DPYTHON_EXECUTABLE:FILEPATH=%s" % zephyr_python,
        "-DPython3_EXECUTABLE:FILEPATH=%s" % zephyr_python,
        "-DBUILD_VERSION=4.4.1-platformio",
        "-DZEPHYR_MODULES=%s" % ";".join(modules),
        "-DEXTRA_DTC_OVERLAY_FILE=%s" % ";".join(overlay_files),
    ]
    if extra_conf_files:
        configure.append("-DEXTRA_CONF_FILE=%s" % ";".join(extra_conf_files))
    subprocess.check_call(configure, env=action_env)
    subprocess.check_call([ninja, "-C", build_dir], env=action_env)

    native_elf = os.path.join(build_dir, "zephyr", "zephyr.elf")
    native_bin = os.path.join(build_dir, "zephyr", "zephyr.bin")
    _require_file(native_elf, "Zephyr ELF")
    _require_file(native_bin, "Zephyr binary")
    shutil.copy2(native_elf, str(target[0]))
    shutil.copy2(native_bin, str(target[1]))
    return 0


def BuildZephyrProgram(build_env):
    outputs = [
        build_env.subst("$PROGPATH"),
        os.path.join(build_env.subst("$BUILD_DIR"), "%s.bin" % build_env.subst("$PROGNAME")),
    ]
    inputs = [
        os.path.join(build_env.subst("$PROJECT_DIR"), "zephyr", "CMakeLists.txt"),
        os.path.join(build_env.subst("$PROJECT_DIR"), "zephyr", "prj.conf"),
    ]
    for root, _, files in os.walk(build_env.subst("$PROJECT_SRC_DIR")):
        inputs.extend(os.path.join(root, name) for name in files)
    return build_env.Command(
        outputs,
        inputs,
        build_env.VerboseAction(_native_zephyr_build, "Building Zephyr with native CMake/Ninja"),
    )


env.AddMethod(BuildZephyrProgram)
