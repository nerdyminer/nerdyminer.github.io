# Relevo

Simulación de despacho en una mina sintética. Usar Python 3.12 y ejecutar desde la carpeta que contiene este archivo.

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python definitions.py

El trabajo relevo ejecuta seis pruebas, genera 40 turnos y materializa los 13 activos con tres controles bloqueantes. Para inspeccionar el grafo y lanzar el trabajo completo con interfaz local, desde la misma carpeta y con el entorno activo:

    dagster dev -f definitions.py

Abrir la dirección local que indique la terminal. Conservar una sola ejecución a la vez, pues los archivos de salida comparten directorio. El diagrama en dag/index.html funciona sin servidor. Para regenerarlo después de modificar las dependencias se necesita también Graphviz con dot en el PATH:

    python diagram.py

Para estudiar las etapas manualmente se pueden ejecutar los siguientes programas por separado. Esta vía omite los tres controles de Dagster:

    python model/roads.py
    python model/test_model.py
    python model/experiment.py
    python model/sensitivity.py
    python model/figures.py

Los programas escriben las tablas en data/ y las figuras en assets/. No necesitan bases de datos ni credenciales. Los resultados de programación lineal pueden variar si el solucionador escoge otra base óptima.

La red vial (bancos, rampas, caminos de superficie y velocidades según la pendiente) está en model/roads.py. De ella salen todos los tiempos de viaje. Al modificarla, el programa python model/roads.py regenera app/network.js para la maqueta.

Para probar la maqueta abrir app/index.html en el navegador. La simulación de la interfaz usa minutos y pasos de tres segundos. El motor de investigación trabaja en segundos y avanza de evento en evento. Las fuentes tipográficas y el enlace de regreso al blog pertenecen a la edición web.

Los identificadores de equipo, el plano, las tareas y los tiempos corresponden a la mina ficticia definida en model/mine.py. Los resultados no constituyen instrucciones de operación.
