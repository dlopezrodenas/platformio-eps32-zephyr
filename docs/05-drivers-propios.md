# 5. Drivers propios

Antes de escribir un driver, comprueba si Zephyr ya ofrece uno para el
`compatible` del dispositivo. Usar un driver upstream proporciona integración
con Devicetree, energía, concurrencia y las APIs del subsistema.

## Opción A: controlador de aplicación

Es el patrón recomendado para un dispositivo privado sencillo. No registra un
`struct device`; encapsula un bus Zephyr y expone una API propia.

Estructura:

```text
lib/my_sensor/
├── include/my_sensor.h
└── src/my_sensor.c
```

Overlay:

```dts
&i2c0 {
    status = "okay";

    my_sensor: sensor@40 {
        compatible = "vendor,my-sensor";
        reg = <0x40>;
        status = "okay";
    };
};
```

`my_sensor.h`:

```c
#pragma once

#include <stdint.h>

int my_sensor_init(void);
int my_sensor_read(int32_t *value);
```

`my_sensor.c`:

```c
#include "my_sensor.h"

#include <errno.h>
#include <zephyr/devicetree.h>
#include <zephyr/drivers/i2c.h>

#define SENSOR_NODE DT_NODELABEL(my_sensor)

static const struct i2c_dt_spec bus = I2C_DT_SPEC_GET(SENSOR_NODE);

int my_sensor_init(void)
{
    return i2c_is_ready_dt(&bus) ? 0 : -ENODEV;
}

int my_sensor_read(int32_t *value)
{
    uint8_t reg = 0x00;
    uint8_t raw[2];
    int rc = i2c_write_read_dt(&bus, &reg, sizeof(reg), raw, sizeof(raw));

    if (rc == 0) {
        *value = ((uint16_t)raw[0] << 8) | raw[1];
    }
    return rc;
}
```

Un `compatible` sin binding puede producir warnings. Para un producto
mantenible añade el binding YAML correspondiente o usa un nodo hijo compatible
con un binding existente.

## Opción B: driver Zephyr formal

Úsalo cuando el dispositivo debe implementar una API estándar (`sensor`,
`gpio`, `display`, `gnss`, etc.), soportar varias instancias o participar en
power management.

Piezas habituales:

```text
drivers/my_sensor/
├── CMakeLists.txt
├── Kconfig
└── my_sensor.c
dts/bindings/sensor/vendor,my-sensor.yaml
zephyr/module.yml
```

Esqueleto abreviado:

```c
#define DT_DRV_COMPAT vendor_my_sensor

#include <zephyr/device.h>
#include <zephyr/drivers/i2c.h>
#include <zephyr/drivers/sensor.h>

struct my_config {
    struct i2c_dt_spec i2c;
};

struct my_data {
    int32_t sample;
};

static int my_init(const struct device *dev)
{
    const struct my_config *cfg = dev->config;
    return i2c_is_ready_dt(&cfg->i2c) ? 0 : -ENODEV;
}

static int my_sample_fetch(const struct device *dev, enum sensor_channel chan)
{
    /* Leer hardware y actualizar dev->data. */
    return 0;
}

static int my_channel_get(const struct device *dev,
                          enum sensor_channel chan,
                          struct sensor_value *val)
{
    const struct my_data *data = dev->data;
    val->val1 = data->sample;
    val->val2 = 0;
    return 0;
}

static const struct sensor_driver_api api = {
    .sample_fetch = my_sample_fetch,
    .channel_get = my_channel_get,
};

#define MY_DEFINE(inst)                                                 \
    static struct my_data data_##inst;                                  \
    static const struct my_config config_##inst = {                     \
        .i2c = I2C_DT_SPEC_INST_GET(inst),                              \
    };                                                                  \
    SENSOR_DEVICE_DT_INST_DEFINE(inst, my_init, NULL,                    \
                                 &data_##inst, &config_##inst,           \
                                 POST_KERNEL, CONFIG_SENSOR_INIT_PRIORITY, \
                                 &api);

DT_INST_FOREACH_STATUS_OKAY(MY_DEFINE)
```

Binding mínimo:

```yaml
description: Sensor privado de ejemplo
compatible: "vendor,my-sensor"
include: [sensor-device.yaml, i2c-device.yaml]
```

Kconfig:

```kconfig
config MY_SENSOR
    bool "Driver para My Sensor"
    default y
    depends on I2C
```

CMake:

```cmake
zephyr_library()
zephyr_library_sources_ifdef(CONFIG_MY_SENSOR my_sensor.c)
```

## Reglas de implementación

- No bloquees durante mucho tiempo en `init`.
- Usa `*_dt_spec` para conservar configuración de Devicetree.
- Devuelve errores POSIX negativos (`-EINVAL`, `-EIO`, `-ETIMEDOUT`).
- Protege buses/estado compartidos con mutex cuando sea necesario.
- Una ISR solo captura estado y agenda trabajo.
- Añade timeouts a transacciones y una estrategia de recuperación.
- Separa el protocolo del chip de la lógica de negocio.
- Prueba el parser/protocolo en nativo y el bus real en HIL.

Consulta la [documentación oficial del modelo de drivers](https://docs.zephyrproject.org/latest/kernel/drivers/index.html).

