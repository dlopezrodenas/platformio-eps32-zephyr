# Zephyr para ESP32 con PlatformIO

Guía práctica para desarrollar aplicaciones Zephyr 4.4.1 sobre la plataforma
local `espressif32` de PlatformIO. Los ejemplos usan las APIs públicas de
Zephyr y una estructura compatible con el builder CMake/Ninja instalado.

> El soporte se valida por combinación de versión de Zephyr, SoC, placa y
> método de ejecución. Que un ejemplo compile no demuestra que el pinout, el
> PHY, la memoria externa o el modo de bajo consumo funcionen en una placa
> concreta.

## Contenido

1. [Primer proyecto](01-primer-proyecto.md)
2. [Estructura, CMake y bibliotecas](02-estructura-cmake-librerias.md)
3. [Kconfig y `prj.conf`](03-kconfig-prj-conf.md)
4. [Devicetree y overlays](04-devicetree-overlays.md)
5. [Drivers propios](05-drivers-propios.md)
6. [Kernel y RTOS](06-kernel-rtos.md)
7. [GPIO, UART, I2C, SPI, PWM y ADC](07-perifericos.md)
8. [Wi-Fi, Ethernet, LoRa y red](08-redes.md)
9. [Energía, suspensión y reanudación](09-energia-sleep.md)
10. [Compilación, diagnóstico y pruebas](10-compilacion-diagnostico.md)

## Requisitos locales

- PlatformIO Core 6.x.
- Plataforma `espressif32` con `framework = zephyr`.
- Zephyr 4.4.1 y HAL Espressif incluidos por el paquete local.
- Zephyr SDK 1.0.1 con el toolchain del SoC.
- CMake, Ninja, DTC y el entorno Python provisionados por la plataforma.

Comprueba la instalación:

```powershell
pio --version
pio platform show espressif32
pio boards espressif32
```

## Principios de diseño

- El código de aplicación utiliza APIs Zephyr, no APIs Arduino o ESP-IDF.
- Los pines y dispositivos se describen en Devicetree.
- Las capacidades se habilitan con Kconfig mediante `prj.conf`.
- `CMakeLists.txt` decide qué fuentes e includes forman la aplicación.
- Se comprueba `device_is_ready()` antes de usar un dispositivo.
- ISR y callbacks hacen poco trabajo; el procesamiento pesado pasa a una cola,
  `k_work`, hilo o máquina de estados.
- Secretos de red nunca se guardan en el repositorio.

## Referencias oficiales

- [PlatformIO: configuración del proyecto](https://docs.platformio.org/en/latest/projectconf/index.html)
- [PlatformIO: estructura del proyecto](https://docs.platformio.org/en/latest/core/userguide/project/cmd_init.html)
- [PlatformIO: creación de librerías](https://docs.platformio.org/en/latest/librarymanager/creating.html)
- [Zephyr: desarrollo de aplicaciones](https://docs.zephyrproject.org/latest/develop/application/index.html)
- [Zephyr: Devicetree](https://docs.zephyrproject.org/latest/build/dts/index.html)
- [Zephyr: servicios del kernel](https://docs.zephyrproject.org/latest/kernel/services/index.html)
- [Zephyr: red](https://docs.zephyrproject.org/latest/connectivity/networking/index.html)

