# PlatformIO ESP32 + Zephyr 4.4.1

Integración experimental de Zephyr 4.4.1 en la plataforma Espressif32 de
PlatformIO. Este repositorio conserva el código fuente de la plataforma
modificada, el instalador portable, la procedencia fijada, las herramientas de
empaquetado y la documentación de desarrollo.

El objetivo es poder compilar aplicaciones Zephyr desde un proyecto PlatformIO
normal:

```ini
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = zephyr
```

> El soporte se declara por combinación de versión, SoC, placa y capacidad.
> Que una placa compile no demuestra todavía su pinout, periféricos externos,
> upload, debug o comportamiento eléctrico real.

## Contenido del repositorio

- `platform-espressif32/`: plataforma 7.0.1 modificada, builder Zephyr y los
  242 manifests con una variante Zephyr explícita.
- `installer/`: instalador Python para crear y desplegar un bundle offline con
  SHA-256, backup, rollback y verificación posterior.
- `scripts/package-zephyr-sdk-windows.ps1`: construcción reproducible del SDK
  Windows fijado, con verificación de todos los archivos descargados.
- `scripts/Update-ZephyrBoardManifests.ps1`: actualización determinista de los
  manifests desde la matriz de placas usada durante el desarrollo.
- `docs/`: guía práctica de proyectos, CMake, Kconfig, Devicetree, drivers,
  kernel, periféricos, red, energía y diagnóstico.
- `provenance.json`: versiones, commits y hashes de los componentes externos.

No se publica la arquitectura interna de arneses, sus contratos, resultados,
evidencias, entornos temporales ni binarios de SDK/framework. Los binarios son
demasiado grandes para el historial Git y se transportan en bundles o assets de
release verificables.

## Trabajo realizado

### 1. Baseline y procedencia

Se fijó Zephyr `v4.4.1` en el commit
`1f6485eca25431b5ff27ce9a754218c9e559bbbb` y `hal_espressif` en
`19f979cfe66bcab09abe3b0b3aa419a664c1606c`. El SDK usado es Zephyr SDK
`1.0.1`. Las revisiones y los SHA-256 completos están en `provenance.json`.

ESP32-P4 queda fuera de este baseline porque Zephyr 4.4.1 no ofrece el soporte
upstream requerido. No se habilita un SoC por similitud con otro.

### 2. Registro del framework en PlatformIO

Se añadió `zephyr` a `platform.json`, asociado al paquete `framework-zephyr`,
al SDK y al builder propio. `platform.py` selecciona paquetes y toolchains en
función del MCU y prepara las dependencias de CMake/Ninja, DTC, Kconfig y las
herramientas de host.

### 3. Builder CMake/Ninja nativo

El builder delegado tradicional de PlatformIO no conservaba correctamente el
grafo de Zephyr 4.4.1: divergían el toolchain, picolibc, includes generados,
targets CMake y líneas de comando. Por ello
`platform-espressif32/builder/frameworks/zephyr.py` delega la compilación
completa al grafo CMake/Ninja de Zephyr y entrega a PlatformIO los artefactos
finales `firmware.elf` y `firmware.bin`.

El adaptador también:

- selecciona el target Zephyr exacto declarado por el manifest;
- configura `ZEPHYR_BASE`, módulos y SDK sin depender de `west` durante build;
- genera el overlay de geometría flash desde `upload.flash_size`;
- elimina particiones heredadas incompatibles con esa geometría;
- mantiene separados los gates futuros de upload, debug y sysbuild.

### 4. Toolchains por arquitectura

Zephyr 4.4.1 usa `ZEPHYR_TOOLCHAIN_VARIANT=zephyr`. El paquete del SDK conserva
el layout canónico y contiene GCC 14.3.0 para:

- `xtensa-espressif_esp32_zephyr-elf`;
- `xtensa-espressif_esp32s2_zephyr-elf`;
- `xtensa-espressif_esp32s3_zephyr-elf`;
- `riscv64-zephyr-elf` para ESP32-C3/C6.

El empaquetador reutiliza archivos locales cuando existen y siempre compara su
SHA-256 antes de extraerlos, lo que permite preparar el paquete en un runner
offline con un directorio de archivos previamente provisionado.

### 5. Catálogo de placas

Los 242 manifests originales se clasificaron y actualizaron:

| SoC | Placas |
| --- | ---: |
| ESP32 | 136 |
| ESP32-S2 | 28 |
| ESP32-S3 | 57 |
| ESP32-C3 | 16 |
| ESP32-C6 | 5 |

Cada manifest declara `frameworks: zephyr` y
`build.zephyr.variant`. Esta asignación habilita la compilación del SoC y su
clase de memoria; no constituye por sí sola validación física de cada placa.

### 6. Flash y PSRAM

La geometría flash procede del manifest de PlatformIO. El overlay generado
define dos particiones acotadas y hace que `slot0` termine exactamente al final
del dispositivo. Esto evita conservar tamaños o particiones del target Zephyr
canónico cuando la placa PlatformIO tiene otra capacidad.

72 manifests declaran PSRAM: 23 ESP32, 17 S2 y 32 S3. La presencia de
`BOARD_HAS_PSRAM` no se usa para inventar un tamaño; la geometría concreta debe
proceder de la variante/DTS o de datos explícitos de placa.

### 7. Estado validado y límites

La compilación mínima quedó validada para ESP32, ESP32-S2, ESP32-S3, ESP32-C3
y ESP32-C6, generando ELF y BIN. También se comprobó un manifest no canónico
(`heltec_wifi_lora_32_V3`) con S3 y flash de 8 MB.

El estado actual es experimental y principalmente **build-only**. Upload,
debug, sysbuild, pinout específico y periféricos externos necesitan validación
por placa física antes de declararse soportados. Instalar el repositorio no
promueve automáticamente esas capacidades.

## Instalación recomendada

El método reproducible es crear un bundle desde una instalación cualificada.
En el equipo que contiene todos los paquetes:

```powershell
python installer\install-platformio-zephyr.py bundle C:\tmp\platformio-zephyr-esp32.zip
```

Transfiere el ZIP y `installer/install-platformio-zephyr.py` al nuevo equipo:

```powershell
python install-platformio-zephyr.py install platformio-zephyr-esp32.zip
python install-platformio-zephyr.py verify
```

El destino predeterminado es `~/.platformio`. Puede cambiarse con
`--platformio-home RUTA` o `PLATFORMIO_CORE_DIR`. Antes de sustituir nada, el
instalador valida el manifest y todos los SHA-256. Los componentes existentes
se guardan bajo `.zephyr-installer-backups/FECHA-HORA`.

Para validar solamente el archivo:

```powershell
python install-platformio-zephyr.py install platformio-zephyr-esp32.zip --verify-only
```

Consulta [la documentación del instalador](installer/README.md) para más
detalles.

## Preparar el SDK en Windows

```powershell
.\scripts\package-zephyr-sdk-windows.ps1 -OutputDir C:\tmp\zephyr-sdk
```

Para un entorno sin red, coloca previamente todos los archivos nombrados en
`provenance.json` dentro de un directorio y usa:

```powershell
.\scripts\package-zephyr-sdk-windows.ps1 `
  -OutputDir C:\tmp\zephyr-sdk `
  -ArchiveDir D:\artefactos\zephyr-sdk-1.0.1
```

## Primer proyecto

La aplicación debe seguir la estructura Zephyr usada por el builder:

```text
mi-proyecto/
├── platformio.ini
├── src/
│   └── main.c
└── zephyr/
    ├── CMakeLists.txt
    ├── prj.conf
    └── app.overlay       # opcional
```

Empieza por [docs/01-primer-proyecto.md](docs/01-primer-proyecto.md). El índice
completo está en [docs/README.md](docs/README.md).

## Actualizaciones

Una actualización de Zephyr, HAL, SDK o plataforma debe tratarse como un nuevo
baseline: fijar commits y hashes, volver a construir los cinco SoC, revisar
todos los mappings y regenerar un bundle. No se deben cambiar ramas o URLs
móviles sin actualizar `provenance.json`.

## Licencias

La plataforma conserva su licencia Apache-2.0 y los componentes externos
mantienen sus respectivas licencias. Los binarios no se redistribuyen dentro
del historial de este repositorio; quien cree un bundle debe conservar los
avisos y licencias incluidos en los paquetes originales.
