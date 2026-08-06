# 7. GPIO, UART, I2C, SPI, PWM y ADC

Todos los ejemplos requieren nodos Devicetree correctos y `status = "okay"`.

## GPIO de salida

```c
#include <zephyr/drivers/gpio.h>

#define LED_NODE DT_ALIAS(status_led)
static const struct gpio_dt_spec led = GPIO_DT_SPEC_GET(LED_NODE, gpios);

int gpio_example(void)
{
    if (!gpio_is_ready_dt(&led)) {
        return -ENODEV;
    }
    int rc = gpio_pin_configure_dt(&led, GPIO_OUTPUT_INACTIVE);
    if (rc < 0) {
        return rc;
    }
    return gpio_pin_toggle_dt(&led);
}
```

## GPIO con interrupción

```c
#define BUTTON_NODE DT_ALIAS(user_button)
static const struct gpio_dt_spec button = GPIO_DT_SPEC_GET(BUTTON_NODE, gpios);
static struct gpio_callback button_cb;
static struct k_work button_work;

static void process_button(struct k_work *work)
{
    /* debounce y lógica fuera de la ISR */
}

static void button_isr(const struct device *port,
                       struct gpio_callback *cb,
                       gpio_port_pins_t pins)
{
    k_work_submit(&button_work);
}

int button_init(void)
{
    if (!gpio_is_ready_dt(&button)) {
        return -ENODEV;
    }
    k_work_init(&button_work, process_button);
    int rc = gpio_pin_configure_dt(&button, GPIO_INPUT);
    if (rc < 0) return rc;
    rc = gpio_pin_interrupt_configure_dt(&button, GPIO_INT_EDGE_TO_ACTIVE);
    if (rc < 0) return rc;
    gpio_init_callback(&button_cb, button_isr, BIT(button.pin));
    return gpio_add_callback(button.port, &button_cb);
}
```

## UART por polling

Overlay con alias:

```dts
/ { aliases { app-uart = &uart1; }; };
&uart1 { status = "okay"; current-speed = <115200>; };
```

Código:

```c
#include <zephyr/drivers/uart.h>

static const struct device *uart = DEVICE_DT_GET(DT_ALIAS(app_uart));

void uart_send(const char *text)
{
    if (!device_is_ready(uart)) return;
    while (*text) uart_poll_out(uart, *text++);
}
```

Para recepción continua usa la API UART interrupt-driven o async si el driver
del SoC la soporta. Los buffers async deben permanecer válidos hasta recibir el
evento de liberación correspondiente.

## I2C

```c
#define SENSOR_NODE DT_NODELABEL(my_sensor)
static const struct i2c_dt_spec sensor = I2C_DT_SPEC_GET(SENSOR_NODE);

int read_register(uint8_t reg, uint8_t *value)
{
    if (!i2c_is_ready_dt(&sensor)) return -ENODEV;
    return i2c_write_read_dt(&sensor, &reg, 1, value, 1);
}
```

Para depurar usa el shell I2C si está disponible:

```conf
CONFIG_SHELL=y
CONFIG_I2C=y
CONFIG_I2C_SHELL=y
```

## SPI

```c
#define RADIO_NODE DT_NODELABEL(radio)
static const struct spi_dt_spec radio = SPI_DT_SPEC_GET(
    RADIO_NODE,
    SPI_WORD_SET(8) | SPI_TRANSFER_MSB,
    0);

int spi_read_id(uint8_t command, uint8_t *id)
{
    if (!spi_is_ready_dt(&radio)) return -ENODEV;

    const struct spi_buf tx_buf = {.buf = &command, .len = 1};
    struct spi_buf rx_buf = {.buf = id, .len = 1};
    const struct spi_buf_set tx = {.buffers = &tx_buf, .count = 1};
    const struct spi_buf_set rx = {.buffers = &rx_buf, .count = 1};
    return spi_transceive_dt(&radio, &tx, &rx);
}
```

Verifica el modo CPOL/CPHA, frecuencia, orden de bits y comportamiento de CS en
el datasheet. Un bus que responde no demuestra que esos parámetros sean seguros.

## PWM

Overlay:

```dts
/ {
    pwmleds {
        compatible = "pwm-leds";
        status_pwm: status_pwm {
            pwms = <&ledc0 0 PWM_MSEC(20) PWM_POLARITY_NORMAL>;
        };
    };
    aliases { pwm-led0 = &status_pwm; };
};
```

Código:

```c
#include <zephyr/drivers/pwm.h>

static const struct pwm_dt_spec pwm = PWM_DT_SPEC_GET(DT_ALIAS(pwm_led0));

int set_half_brightness(void)
{
    if (!pwm_is_ready_dt(&pwm)) return -ENODEV;
    return pwm_set_pulse_dt(&pwm, pwm.period / 2);
}
```

## ADC

La forma preferida es `adc_dt_spec` con un nodo `zephyr,user` o un canal
descrito por el binding del ADC:

```c
#include <zephyr/drivers/adc.h>

#define USER_NODE DT_PATH(zephyr_user)
static const struct adc_dt_spec channel = ADC_DT_SPEC_GET_BY_IDX(USER_NODE, 0);

int read_adc(int32_t *millivolts)
{
    int16_t raw;
    struct adc_sequence sequence = {
        .buffer = &raw,
        .buffer_size = sizeof(raw),
    };
    if (!adc_is_ready_dt(&channel)) return -ENODEV;
    int rc = adc_channel_setup_dt(&channel);
    if (rc < 0) return rc;
    rc = adc_sequence_init_dt(&channel, &sequence);
    if (rc < 0) return rc;
    rc = adc_read_dt(&channel, &sequence);
    if (rc < 0) return rc;
    *millivolts = raw;
    return adc_raw_to_millivolts_dt(&channel, millivolts);
}
```

La atenuación y referencia del ADC ESP32 dependen del SoC y del driver. Calibra
contra una referencia física si el valor se usa para batería o instrumentación.

