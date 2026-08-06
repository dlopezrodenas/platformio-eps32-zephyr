# 3. Kconfig y `prj.conf`

Kconfig selecciona funcionalidades de compilación. `prj.conf` no describe
pines: habilita subsistemas, drivers y parámetros.

## Configuración básica

```conf
CONFIG_PRINTK=y
CONFIG_LOG=y
CONFIG_LOG_DEFAULT_LEVEL=3
CONFIG_ASSERT=y
CONFIG_MAIN_STACK_SIZE=4096
CONFIG_HEAP_MEM_POOL_SIZE=16384
```

No copies opciones a ciegas. Comprueba el resultado en:

```text
.pio/build/<entorno>/zephyr/.config
```

Si una línea solicitada no aparece, Kconfig puede haberla desactivado por una
dependencia incumplida. El log de configuración suele indicar el motivo.

## Separar configuraciones

Puedes mantener fragmentos:

```text
zephyr/
├── prj.conf
├── debug.conf
├── network.conf
└── app.overlay
```

El builder siempre carga `zephyr/prj.conf`. La integración local permite añadir
fragmentos generados para PSRAM mediante opciones de placa, pero todavía no
expone una opción genérica `CONF_FILE` en `platformio.ini`. Para una composición
propia, incluye las opciones estables en `prj.conf` o amplía el adaptador.

## Configuración por funcionalidad

GPIO/I2C/SPI/UART:

```conf
CONFIG_GPIO=y
CONFIG_SERIAL=y
CONFIG_I2C=y
CONFIG_SPI=y
```

Trabajo diferido y temporizadores forman parte del kernel y normalmente no
requieren una opción adicional. Para colas o pools, dimensiona memoria y stacks
según mediciones.

Red:

```conf
CONFIG_NETWORKING=y
CONFIG_NET_IPV4=y
CONFIG_NET_IPV6=n
CONFIG_NET_SOCKETS=y
CONFIG_NET_CONNECTION_MANAGER=y
CONFIG_NET_MGMT=y
```

Shell de diagnóstico, útil durante bring-up:

```conf
CONFIG_SHELL=y
CONFIG_DEVICE_SHELL=y
CONFIG_KERNEL_SHELL=y
CONFIG_NET_SHELL=y
```

Estas opciones aumentan flash y RAM; desactívalas en producción si no son
necesarias.

## Configuración desde código

Evita condicionales basados en macros inventadas. Usa símbolos Kconfig:

```c
#include <zephyr/sys/util.h>

#if IS_ENABLED(CONFIG_LOG)
/* funcionalidad compilada solo cuando CONFIG_LOG=y */
#endif
```

Define opciones propias con `zephyr/Kconfig` solo si conectas ese archivo al
árbol Kconfig. En un proyecto pequeño suele bastar con constantes de aplicación
en una cabecera; para variantes mantenibles, crea un módulo Zephyr formal.

