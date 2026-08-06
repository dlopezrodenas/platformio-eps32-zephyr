# Instalador portable PlatformIO Zephyr/Espressif32

El instalador conserva exactamente la plataforma, los 242 manifests, el
builder, Zephyr 4.4.1 con sus módulos y el SDK/toolchains. No copia la
arquitectura interna de arneses, cachés, builds, evidencias, credenciales ni
estado personal.

## 1. Crear el bundle en el equipo cualificado

Desde el directorio `.platformio`:

```powershell
python .github\install-platformio-zephyr.py bundle C:\tmp\platformio-zephyr-esp32.zip
```

El proceso puede tardar y el ZIP será grande porque contiene SDK y toolchains.
Cada archivo queda fijado por tamaño y SHA-256.

## 2. Instalar en otro equipo

Es necesario tener Python 3.9 o posterior. PlatformIO puede estar cerrado
durante la sustitución para evitar archivos bloqueados.

```powershell
python install-platformio-zephyr.py install platformio-zephyr-esp32.zip
python install-platformio-zephyr.py verify
```

Por defecto se instala en `~/.platformio`. Se puede elegir otra ubicación con
`--platformio-home RUTA` o mediante `PLATFORMIO_CORE_DIR`.

Antes de modificar nada, `install` valida todo el ZIP. Los componentes
existentes se mueven a `.zephyr-installer-backups/FECHA-HORA`; si una operación
falla, los ya sustituidos se restauran. `--verify-only` permite validar el ZIP
sin instalarlo.

## Alcance

El bundle es una instantánea portable, no un instalador que descargue ramas
móviles. Esto permite reproducir el estado validado incluso sin red. El soporte
actual sigue siendo experimental/build-only donde así lo indiquen los contratos
del arnés; instalarlo no convierte gates HIL pendientes en capacidades
verificadas.
