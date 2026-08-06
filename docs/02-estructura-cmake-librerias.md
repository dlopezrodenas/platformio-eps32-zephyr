# 2. Estructura, CMake y bibliotecas

## Responsabilidad de cada directorio

```text
include/                 cabeceras públicas del proyecto
lib/<nombre>/include/    cabeceras públicas de una librería privada
lib/<nombre>/src/        implementación y cabeceras privadas
src/                     código de la aplicación
test/                    pruebas PlatformIO
zephyr/                  aplicación CMake, Kconfig y overlays
```

La integración actual ejecuta CMake/Ninja directamente. Por eso el
`CMakeLists.txt` debe añadir explícitamente las fuentes y rutas de cabeceras.

## CMake recomendado

`zephyr/CMakeLists.txt`:

```cmake
cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(mi_aplicacion)

file(GLOB_RECURSE app_sources CONFIGURE_DEPENDS
    ../src/*.c ../src/*.cpp
    ../lib/*.c ../lib/*.cpp)

target_sources(app PRIVATE ${app_sources})
target_include_directories(app PRIVATE ../include)

file(GLOB library_dirs LIST_DIRECTORIES true ../lib/*)
foreach(library_dir ${library_dirs})
    if(IS_DIRECTORY ${library_dir}/include)
        target_include_directories(app PRIVATE ${library_dir}/include)
    endif()
    if(IS_DIRECTORY ${library_dir}/src)
        target_include_directories(app PRIVATE ${library_dir}/src)
    endif()
endforeach()
```

Para proyectos grandes es preferible enumerar las fuentes, porque evita que
archivos de ejemplo o específicos de otra plataforma entren accidentalmente:

```cmake
target_sources(app PRIVATE
    ../src/main.c
    ../lib/sensors/src/temperature.c
    ../lib/protocol/src/frame.c)

target_include_directories(app PRIVATE
    ../include
    ../lib/sensors/include
    ../lib/protocol/include)
```

## Librería privada de ejemplo

```text
lib/blinker/
├── library.json
├── include/
│   └── blinker.h
└── src/
    └── blinker.c
```

`lib/blinker/include/blinker.h`:

```c
#pragma once

#include <zephyr/device.h>
#include <zephyr/drivers/gpio.h>

int blinker_init(const struct gpio_dt_spec *led);
int blinker_set(bool enabled);
```

`lib/blinker/src/blinker.c`:

```c
#include "blinker.h"

static struct gpio_dt_spec output;

int blinker_init(const struct gpio_dt_spec *led)
{
    if (!gpio_is_ready_dt(led)) {
        return -ENODEV;
    }
    output = *led;
    return gpio_pin_configure_dt(&output, GPIO_OUTPUT_INACTIVE);
}

int blinker_set(bool enabled)
{
    return gpio_pin_set_dt(&output, enabled);
}
```

`library.json` sirve como metadato para PlatformIO, aunque la inclusión real de
esta librería en el build Zephyr la realiza CMake:

```json
{
  "name": "blinker",
  "version": "0.1.0",
  "build": {
    "srcDir": "src",
    "includeDir": "include"
  }
}
```

## Librerías Zephyr completas

Cuando una librería necesita opciones Kconfig, Devicetree o generación de
código, conviértela en módulo Zephyr (`zephyr/module.yml`, `Kconfig` y
`CMakeLists.txt`). El adaptador local descubre módulos materializados dentro del
paquete de framework, pero todavía no expone una opción de proyecto estable para
registrar módulos externos arbitrarios. Para código privado del proyecto usa el
patrón `lib/` anterior o amplía el builder de forma explícita y verificable.

