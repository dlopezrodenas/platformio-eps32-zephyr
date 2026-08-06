# 4. Devicetree y overlays

Devicetree describe el hardware existente: buses, direcciones, pines,
interrupciones y dispositivos. Kconfig habilita el código que sabe manejarlo.

## Overlay principal

Crea `zephyr/app.overlay`. Zephyr lo detecta automáticamente porque `zephyr/`
es el directorio de la aplicación CMake.

Ejemplo para habilitar I2C y crear un sensor:

```dts
&i2c0 {
    status = "okay";
    clock-frequency = <I2C_BITRATE_STANDARD>;

    sensor@44 {
        compatible = "sensirion,sht4x";
        reg = <0x44>;
        status = "okay";
    };
};
```

Los nombres `i2c0`, `spi2`, `uart1`, etc. dependen del DTS de la placa. No los
supongas: inspecciona el árbol generado.

## Alias para la aplicación

```dts
/ {
    aliases {
        status-led = &status_led;
        user-button = &user_button;
    };

    leds {
        compatible = "gpio-leds";
        status_led: led_0 {
            gpios = <&gpio0 2 GPIO_ACTIVE_HIGH>;
        };
    };

    buttons {
        compatible = "gpio-keys";
        user_button: button_0 {
            gpios = <&gpio0 0 (GPIO_PULL_UP | GPIO_ACTIVE_LOW)>;
        };
    };
};
```

Uso desde C:

```c
#define LED_NODE DT_ALIAS(status_led)
#if !DT_NODE_HAS_STATUS(LED_NODE, okay)
#error "Falta el alias status-led"
#endif

static const struct gpio_dt_spec led = GPIO_DT_SPEC_GET(LED_NODE, gpios);
```

## Dispositivo SPI externo

```dts
&spi2 {
    status = "okay";
    pinctrl-0 = <&spi2_default>;
    pinctrl-names = "default";
    cs-gpios = <&gpio0 8 GPIO_ACTIVE_LOW>;

    radio: radio@0 {
        compatible = "semtech,sx1262";
        reg = <0>;
        spi-max-frequency = <8000000>;
        reset-gpios = <&gpio0 12 GPIO_ACTIVE_LOW>;
        busy-gpios = <&gpio0 13 GPIO_ACTIVE_HIGH>;
        dio1-gpios = <&gpio0 14 GPIO_ACTIVE_HIGH>;
        status = "okay";
    };
};
```

Las propiedades exactas deben coincidir con el binding YAML del driver. Consulta
`dts/bindings/` en Zephyr; una propiedad válida para otro driver no es
intercambiable.

## Overlays por placa

Para una aplicación compatible con varias placas:

```text
zephyr/
├── app.overlay
└── boards/
    ├── esp32_devkitc_esp32_procpu.overlay
    └── esp32s3_devkitc_esp32s3_procpu.overlay
```

El nombre automático de overlays por placa puede variar con los qualifiers de
Zephyr. Verifica en el log la línea `Found devicetree overlay`. Si el archivo no
aparece, no fue aplicado.

## Diagnóstico

Después de compilar revisa:

```text
.pio/build/<entorno>/zephyr/zephyr.dts
.pio/build/<entorno>/zephyr/include/generated/zephyr/devicetree_generated.h
```

Busca el nodo y confirma `status = "okay"`, `reg`, GPIOs y pinctrl efectivos.
Nunca valides un overlay solo porque CMake no emitió error.

## Placas Zephyr fuera del árbol

Un archivo `boards/*.json` de PlatformIO únicamente mapea a un target Zephyr.
Una placa Zephyr nueva necesita DTS, YAML, defconfig, metadata y `BOARD_ROOT`.
El builder local todavía no ofrece `board_build.zephyr.board_root`; hasta que se
implemente, prefiere un BSP upstream existente más un `app.overlay`, o amplía el
builder y añade una prueba de contrato para `BOARD_ROOT`.

