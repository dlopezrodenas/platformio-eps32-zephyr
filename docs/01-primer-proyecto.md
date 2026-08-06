# 1. Primer proyecto

## Desde PlatformIO Home o VS Code

1. Selecciona **New Project**.
2. Elige una placa ESP32 cuyo manifest declare `zephyr`.
3. Selecciona **Zephyr** como framework.
4. Crea el proyecto.

La estructura mínima generada debe ser:

```text
mi-proyecto/
├── platformio.ini
├── include/
├── lib/
├── src/
│   └── main.c
├── test/
└── zephyr/
    ├── CMakeLists.txt
    └── prj.conf
```

## Desde terminal

```powershell
New-Item -ItemType Directory MiProyecto
pio project init --project-dir MiProyecto --board esp32dev `
  --project-option "framework=zephyr"
```

Ejemplo de `platformio.ini`:

```ini
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = zephyr
monitor_speed = 115200
```

El target Zephyr exacto procede de `build.zephyr.variant` en el manifest de la
placa. Para verlo:

```powershell
pio boards esp32dev --json-output
Get-Content "$env:USERPROFILE\.platformio\platforms\espressif32\boards\esp32dev.json"
```

## Aplicación mínima

`src/main.c`:

```c
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

int main(void)
{
    printk("Hola desde Zephyr sobre ESP32\n");
    return 0;
}
```

`zephyr/prj.conf`:

```conf
CONFIG_PRINTK=y
CONFIG_CONSOLE=y
```

Compila:

```powershell
pio run
```

Limpia y recompila cuando cambies de placa, target o geometría de memoria:

```powershell
pio run -t clean
pio run
```

Abre el monitor serie:

```powershell
pio device monitor -b 115200
```

## Qué genera el build

En `.pio/build/<entorno>/` encontrarás:

```text
firmware.elf
firmware.bin
zephyr/zephyr.elf
zephyr/zephyr.bin
zephyr/.config
zephyr/zephyr.dts
zephyr/include/generated/
```

`zephyr/.config` es la configuración Kconfig efectiva. `zephyr/zephyr.dts` es
el árbol Devicetree final tras aplicar overlays. Ambos son esenciales para
diagnosticar el proyecto.

## Una placa personalizada de PlatformIO

Un JSON bajo `boards/` selecciona un target Zephyr existente; no define el
hardware por sí solo:

```json
{
  "build": {
    "mcu": "esp32s3",
    "zephyr": {
      "variant": "esp32s3_devkitc/esp32s3/procpu"
    }
  },
  "frameworks": ["zephyr"],
  "name": "Mi placa ESP32-S3",
  "upload": {
    "flash_size": "8MB",
    "maximum_ram_size": 327680,
    "maximum_size": 8388608
  },
  "vendor": "Local"
}
```

Usa un target upstream que corresponda realmente al SoC y añade las diferencias
de la placa en `zephyr/app.overlay`. No reutilices un target solo porque comparte
la misma familia de MCU.

