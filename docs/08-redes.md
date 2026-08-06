# 8. Wi-Fi, Ethernet, LoRa y red

Las interfaces de red Zephyr convergen en `struct net_if`, sockets BSD y el
Connection Manager. El driver y Devicetree concretos siguen dependiendo del
hardware.

## Base de red IP

```conf
CONFIG_NETWORKING=y
CONFIG_NET_IPV4=y
CONFIG_NET_IPV6=n
CONFIG_NET_TCP=y
CONFIG_NET_UDP=y
CONFIG_NET_SOCKETS=y
CONFIG_NET_CONNECTION_MANAGER=y
CONFIG_NET_MGMT=y
CONFIG_DNS_RESOLVER=y
```

Cliente TCP abreviado:

```c
#include <zephyr/net/socket.h>

int send_tcp(const struct sockaddr *addr, socklen_t addr_len,
             const uint8_t *data, size_t len)
{
    int fd = socket(addr->sa_family, SOCK_STREAM, IPPROTO_TCP);
    if (fd < 0) return -errno;

    int rc = connect(fd, addr, addr_len);
    if (rc == 0) {
        ssize_t sent = send(fd, data, len, 0);
        rc = sent == (ssize_t)len ? 0 : -EIO;
    } else {
        rc = -errno;
    }
    close(fd);
    return rc;
}
```

En producción añade timeouts, reconexión con backoff, TLS, validación de
certificados y manejo de envíos parciales.

## Wi-Fi

Configuración orientativa:

```conf
CONFIG_NETWORKING=y
CONFIG_NET_L2_WIFI_MGMT=y
CONFIG_WIFI=y
CONFIG_WIFI_USE_NATIVE_NETWORKING=y
CONFIG_NET_DHCPV4=y
CONFIG_NET_MGMT_EVENT=y
CONFIG_NET_CONNECTION_MANAGER=y
CONFIG_NET_CONNECTION_MANAGER_MONITOR_STACK_SIZE=2048
```

La disponibilidad exacta de símbolos y firmware RF depende del driver Espressif
del baseline. Comprueba `.config`; para Wi-Fi/BLE pueden ser necesarios blobs
del HAL Espressif que deben estar incluidos de forma reproducible en el paquete.

Conexión mediante management API:

```c
#include <zephyr/net/net_if.h>
#include <zephyr/net/wifi_mgmt.h>

int wifi_connect(const char *ssid, const char *password)
{
    struct net_if *iface = net_if_get_default();
    struct wifi_connect_req_params params = {0};

    params.ssid = (const uint8_t *)ssid;
    params.ssid_length = strlen(ssid);
    params.psk = (const uint8_t *)password;
    params.psk_length = strlen(password);
    params.security = WIFI_SECURITY_TYPE_PSK;
    params.channel = WIFI_CHANNEL_ANY;
    params.band = WIFI_FREQ_BAND_UNKNOWN;

    return net_mgmt(NET_REQUEST_WIFI_CONNECT, iface,
                    &params, sizeof(params));
}
```

Registra callbacks para `NET_EVENT_WIFI_CONNECT_RESULT`, desconexión y eventos
de dirección IP. La petición aceptada no significa que DHCP haya terminado.

No guardes SSID/clave directamente en `prj.conf`, `platformio.ini` ni fuentes.
Usa provisioning, almacenamiento protegido o variables inyectadas localmente.

## Ethernet

Necesitas un MAC soportado y el PHY descrito correctamente. En placas ESP32 con
PHY externo, Devicetree debe reflejar MDIO/MDC, reset, dirección PHY, reloj y
modo RMII/MII. No copies el overlay de otra placa sin revisar el esquema.

Configuración base:

```conf
CONFIG_NETWORKING=y
CONFIG_ETHERNET=y
CONFIG_NET_L2_ETHERNET=y
CONFIG_NET_DHCPV4=y
CONFIG_NET_CONNECTION_MANAGER=y
CONFIG_NET_MGMT=y
```

Obtén la interfaz por Devicetree o recórrela con `net_if_foreach`. Espera el
evento de carrier y una dirección válida antes de abrir sockets.

Si tu placa usa un controlador Ethernet SPI (por ejemplo W5500), habilita su
driver y declara SPI, CS, reset e interrupción según su binding; no habilites el
MAC Ethernet interno.

## LoRa

Zephyr diferencia la API LoRa para radios y los stacks LoRaWAN. Para SX1262,
primero debe existir un nodo Devicetree válido y el driver correspondiente.

Configuración orientativa para la API LoRa:

```conf
CONFIG_SPI=y
CONFIG_GPIO=y
CONFIG_LORA=y
```

Transmisión punto a punto:

```c
#include <zephyr/drivers/lora.h>

#define LORA_NODE DT_ALIAS(lora0)
static const struct device *lora = DEVICE_DT_GET(LORA_NODE);

int lora_send_example(void)
{
    static const uint8_t payload[] = "hola";
    struct lora_modem_config cfg = {
        .frequency = 868100000,
        .bandwidth = BW_125_KHZ,
        .datarate = SF_7,
        .preamble_len = 8,
        .coding_rate = CR_4_5,
        .tx_power = 10,
        .tx = true,
    };

    if (!device_is_ready(lora)) return -ENODEV;
    int rc = lora_config(lora, &cfg);
    if (rc < 0) return rc;
    return lora_send(lora, payload, sizeof(payload) - 1);
}
```

Frecuencia, potencia, duty cycle y dwell time dependen de la región y normativa.
La API LoRa no implementa Meshtastic ni LoRaWAN por sí sola.

Para LoRaWAN usa el subsistema LoRaWAN y su API de join/send, además de claves y
parámetros regionales provisionados de forma segura.

## Diagnóstico de red

Durante bring-up:

```conf
CONFIG_SHELL=y
CONFIG_NET_SHELL=y
CONFIG_NET_STATISTICS=y
CONFIG_NET_LOG=y
```

Comandos típicos del shell incluyen inspección de interfaces, direcciones,
rutas, estadísticas y ping según los módulos habilitados. Retira logging
verboso y shell de imágenes de producción si afectan memoria o seguridad.

Referencias oficiales:

- [Networking](https://docs.zephyrproject.org/latest/connectivity/networking/index.html)
- [Wi-Fi management](https://docs.zephyrproject.org/latest/connectivity/networking/api/wifi.html)
- [Ethernet](https://docs.zephyrproject.org/latest/connectivity/networking/api/ethernet.html)
- [LoRa](https://docs.zephyrproject.org/latest/hardware/peripherals/lora.html)

