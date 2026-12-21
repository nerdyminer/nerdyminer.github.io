# p80-soft-sensor

Sensor virtual del P80 de la alimentación a flotación, orquestado con Dagster.

Esta versión del proyecto parte de la versión con particiones diarias, un historizador emulado
con SQLite, una carpeta donde el laboratorio deja sus ensayos, sensores, automatización
declarativa, un componente de chequeos de rango y un job de ops que escribe la ficha del
modelo. Sobre ella agrega:

- Registro: Mensajes propios con `context.log`, captura del logger estándar `p80_soft_sensor`
  y un archivo de advertencias en `dagster_home/p80_soft_sensor.log`, configurados en
  `dagster_home/dagster.yaml`.
- Un historizador abierto en modo de sólo lectura.
- Un contrato de datos para los ensayos del laboratorio (`defs/contracts/p80_lab_assays.yaml`),
  revisado por un chequeo bloqueante, y un chequeo de cambios de esquema.
- El job `lab_checks_job`, que ejecuta sólo los chequeos de los ensayos.
- Pruebas unitarias de assets, ops, configuración, jobs particionados, chequeos y contratos.

## Uso

1. Crear un entorno virtual e instalar el proyecto con sus herramientas de desarrollo:
   `pip install --editable . --group dev`.
2. Preparar las fuentes de datos a partir de los dos CSV del proyecto:
   `python scripts/prepare_data.py grinding_hourly.csv p80_lab_daily.csv`.
3. Copiar `.env.example` como `.env` y fijar `DAGSTER_HOME` en la carpeta `dagster_home`
   (con su ruta completa).
4. Validar las definiciones con `dg check defs`.
5. Cargar el historial de una sola vez:
   `dg launch --assets grinding_hourly,grinding_blocks --partition-range 2016-01-01...2018-07-31`.
6. Levantar la interfaz y el daemon con `dg dev`, abrir http://127.0.0.1:3000 y activar la
   programación y los sensores en la pestaña Automation.
7. Reevaluar los chequeos de los ensayos sin volver a cargarlos con
   `dg launch --job lab_checks_job`.
8. Ejecutar las pruebas con `pytest`.
