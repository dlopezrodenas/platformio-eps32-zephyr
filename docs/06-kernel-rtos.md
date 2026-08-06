# 6. Kernel y RTOS

## Hilos

```c
#include <zephyr/kernel.h>

#define STACK_SIZE 2048
#define PRIORITY 5

static void worker(void *a, void *b, void *c)
{
    while (true) {
        /* trabajo periódico */
        k_sleep(K_MSEC(500));
    }
}

K_THREAD_DEFINE(worker_id, STACK_SIZE, worker,
                NULL, NULL, NULL, PRIORITY, 0, 0);
```

En Zephyr, un número de prioridad menor representa una prioridad cooperativa o
preventiva más alta según el rango configurado. Evita prioridades arbitrarias;
documenta latencia, periodo y peor tiempo de ejecución.

## Semáforos

```c
K_SEM_DEFINE(data_ready, 0, 1);

/* productor o callback */
k_sem_give(&data_ready);

/* consumidor */
if (k_sem_take(&data_ready, K_SECONDS(1)) == 0) {
    /* consumir */
}
```

## Mutex

```c
K_MUTEX_DEFINE(state_lock);

k_mutex_lock(&state_lock, K_FOREVER);
/* acceso al estado compartido */
k_mutex_unlock(&state_lock);
```

No uses mutex desde una ISR. Para comunicar una ISR con un hilo usa semáforos,
colas o `k_work` compatibles con contexto de interrupción.

## Cola de mensajes

```c
struct sample {
    int32_t value;
    int64_t timestamp;
};

K_MSGQ_DEFINE(samples, sizeof(struct sample), 8, 4);

struct sample out = {.value = 42, .timestamp = k_uptime_get()};
k_msgq_put(&samples, &out, K_NO_WAIT);

struct sample in;
if (k_msgq_get(&samples, &in, K_FOREVER) == 0) {
    /* procesar */
}
```

Define qué ocurre cuando la cola se llena: descartar, sobrescribir, aplicar
backpressure o elevar un error. No ignores `-ENOMSG`/`-EAGAIN`.

## Trabajo diferido

```c
static void read_sensor(struct k_work *work)
{
    /* ejecución fuera de la ISR */
}

K_WORK_DEFINE(sensor_work, read_sensor);

/* callback/ISR */
k_work_submit(&sensor_work);
```

Trabajo periódico:

```c
static void periodic(struct k_work *work);
K_WORK_DELAYABLE_DEFINE(periodic_work, periodic);

static void periodic(struct k_work *work)
{
    /* trabajo */
    k_work_reschedule(&periodic_work, K_SECONDS(10));
}
```

## Temporizadores

Los callbacks de `k_timer` tienen restricciones de contexto. Para trabajo que
pueda bloquear, el callback debe dar un semáforo o enviar `k_work`:

```c
static void timer_expired(struct k_timer *timer)
{
    k_work_submit(&sensor_work);
}

K_TIMER_DEFINE(sample_timer, timer_expired, NULL);

/* inicio */
k_timer_start(&sample_timer, K_SECONDS(1), K_SECONDS(1));
```

## Memoria

- Prefiere asignación estática para caminos críticos.
- Usa `k_malloc` solo cuando hayas definido límites y manejo de fallo.
- Mide stacks con el thread analyzer o funciones de stack usage.
- Dimensiona `CONFIG_MAIN_STACK_SIZE`, workqueue y stacks de red con evidencia.
- No accedas a un buffer después de entregarlo a otra cola/subsistema sin un
  contrato de propiedad claro.

Referencia: [servicios del kernel Zephyr](https://docs.zephyrproject.org/latest/kernel/services/index.html).

