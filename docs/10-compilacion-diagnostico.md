# 10. Compilación, diagnóstico y pruebas

## Comandos habituales

```powershell
# Compilar todos los entornos
pio run

# Compilar uno
pio run -e esp32s3

# Build limpio
pio run -e esp32s3 -t clean
pio run -e esp32s3

# Salida detallada
pio run -e esp32s3 -v

# Monitor
pio device monitor -b 115200
```

Upload/debug/sysbuild necesitan validación específica por placa. No ejecutes
`pio run -t upload` basándote únicamente en que el build terminó.

## Diagnóstico por capa

### 1. Manifest PlatformIO

Confirma:

- `frameworks` contiene `zephyr`.
- `build.mcu` coincide con el SoC.
- `build.zephyr.variant` es un target Zephyr existente.
- `upload.flash_size` es la geometría real.

### 2. CMake

Errores frecuentes:

- Falta `zephyr/CMakeLists.txt`.
- No hay fuentes en `src/` o no se añadieron con `target_sources`.
- Includes privados no aparecen en `target_include_directories`.
- Se cambió de target sin limpiar el cache.

### 3. Kconfig

Revisa `.pio/build/<env>/zephyr/.config`. Si un símbolo queda desactivado,
busca sus dependencias en Kconfig y en el log.

### 4. Devicetree

Revisa `.pio/build/<env>/zephyr/zephyr.dts`. Confirma que el overlay fue
encontrado y que los nodos están `okay`.

### 5. Toolchain y Python

El log debe mostrar:

- Zephyr 4.4.1.
- target/qualifiers esperados.
- Python del venv Zephyr.
- Zephyr SDK/toolchain del SoC.
- Ninja moderno.
- `esptool>=5.0.2` para la integración Espressif de este baseline.

## Logging

`prj.conf`:

```conf
CONFIG_LOG=y
CONFIG_LOG_DEFAULT_LEVEL=3
CONFIG_LOG_MODE_DEFERRED=y
```

Código:

```c
#include <zephyr/logging/log.h>
LOG_MODULE_REGISTER(app, LOG_LEVEL_INF);

void example(int rc)
{
    LOG_INF("Aplicación iniciada");
    if (rc < 0) {
        LOG_ERR("Operación fallida: %d", rc);
    }
}
```

No registres claves, tokens ni datos personales. El logging desde ISR debe ser
mínimo y compatible con el modo configurado.

## Assertions y errores

Usa assertions para invariantes de programación, no para errores externos
recuperables:

```c
__ASSERT_NO_MSG(buffer != NULL);

if (!device_is_ready(dev)) {
    return -ENODEV;
}
```

## Pruebas

Pirámide recomendada:

1. Contratos estáticos: manifests, CMake, Kconfig y overlays.
2. Tests nativos: parsers, protocolos y máquinas de estados sin hardware.
3. Builds limpios por target y negativos de mapeo.
4. QEMU cuando modele el SoC/periférico.
5. HIL: flash, boot, UART, buses y debug.
6. Pruebas de sistema: red, interoperabilidad, energía y recuperación.

Un test de boot puede emitir un marcador inequívoco:

```c
printk("APP_BOOT_OK board=%s\n", CONFIG_BOARD_TARGET);
```

El arnés debe exigir el marcador, timeout, código de salida, artefactos y logs
saneados. Dos ejecuciones limpias ayudan a detectar resultados accidentales.

## Checklist antes de flashear

- [ ] Revisión física confirmada.
- [ ] Target Zephyr exacto.
- [ ] Flash, PSRAM y modo eléctrico verificados.
- [ ] Overlay contrastado con esquema oficial.
- [ ] Build limpio reproducible.
- [ ] Offset y formato de imagen confirmados para el runner.
- [ ] Método de recuperación disponible.
- [ ] Puerto y dispositivo identificados sin ambigüedad.

