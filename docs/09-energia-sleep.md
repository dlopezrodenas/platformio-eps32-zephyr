# 9. Energía, suspensión y reanudación

Zephyr separa la política de energía del sistema y la gestión de energía de
dispositivos. En ESP32, los estados realmente disponibles dependen del SoC,
reloj, consola, radios, wake sources y soporte del HAL.

## Espera cooperativa

```c
k_sleep(K_SECONDS(5));
```

Esto bloquea el hilo, no garantiza deep sleep. El kernel puede entrar en idle si
no queda trabajo listo.

## Runtime power management de dispositivos

```conf
CONFIG_PM=y
CONFIG_PM_DEVICE=y
CONFIG_PM_DEVICE_RUNTIME=y
```

Uso genérico:

```c
#include <zephyr/pm/device_runtime.h>

int use_device(const struct device *dev)
{
    int rc = pm_device_runtime_get(dev);
    if (rc < 0) return rc;

    /* operación con el dispositivo */

    return pm_device_runtime_put(dev);
}
```

No todos los drivers implementan runtime PM. Comprueba el retorno y el soporte
del driver concreto.

## Suspender explícitamente un dispositivo

```c
#include <zephyr/pm/device.h>

int rc = pm_device_action_run(dev, PM_DEVICE_ACTION_SUSPEND);
/* ... */
rc = pm_device_action_run(dev, PM_DEVICE_ACTION_RESUME);
```

No suspendas un bus mientras un hijo tiene una transacción activa. Modela
dependencias y orden de apagado.

## Política del sistema

Configuración orientativa:

```conf
CONFIG_PM=y
CONFIG_PM_POLICY_DEFAULT=y
CONFIG_TICKLESS_KERNEL=y
```

Zephyr selecciona un estado permitido según el tiempo hasta el siguiente evento.
Los estados definidos por la plataforma se inspeccionan mediante Devicetree y la
configuración generada. No asumas que `CONFIG_PM=y` activa deep sleep.

## Bloquear temporalmente estados profundos

Durante una operación crítica puedes usar restricciones de política si están
habilitadas:

```c
#include <zephyr/pm/policy.h>

pm_policy_state_lock_get(PM_STATE_SUSPEND_TO_RAM, PM_ALL_SUBSTATES);
/* transferencia o escritura crítica */
pm_policy_state_lock_put(PM_STATE_SUSPEND_TO_RAM, PM_ALL_SUBSTATES);
```

Equilibra cada `get` con un `put`, incluso en rutas de error.

## Wake sources

Un pin, temporizador, UART o periférico solo puede despertar al SoC si:

1. El hardware lo soporta en ese estado.
2. El pin pertenece al dominio que permanece alimentado.
3. Devicetree/pinctrl conserva la configuración necesaria.
4. El driver y HAL implementan la ruta de suspensión/reanudación.

Para GPIO de wake, declara el GPIO conforme al binding de la placa/SoC y valida
en hardware consumo, flancos espurios y reanudación repetida.

## Secuencia recomendada

1. Detén nuevas operaciones.
2. Vacía UART/SPI y confirma escrituras de almacenamiento.
3. Desconecta red limpiamente si el protocolo lo requiere.
4. Suspende dispositivos externos y corta sus enables mediante GPIO/regulador.
5. Configura fuentes de wake.
6. Permite que la política entre en el estado objetivo.
7. Al despertar, valida causa, reanuda dependencias y restaura estado.

## Medición

- Mide corriente con hardware; QEMU no valida consumo.
- Registra promedio, picos, tiempo de entrada y tiempo de wake.
- Prueba batería baja, reset durante suspensión y wake repetido.
- Consola, logging, USB, Wi-Fi y LEDs pueden impedir el consumo esperado.
- Distingue light sleep, deep sleep y apagado de periféricos en la evidencia.

Referencia: [Power management](https://docs.zephyrproject.org/latest/services/pm/index.html).

