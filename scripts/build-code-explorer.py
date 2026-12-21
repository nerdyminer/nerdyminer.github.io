"""Genera los exploradores de código de las clases que acompañan un proyecto de ejemplo.

Cada explorador es una página HTML autocontenida que recorre, en orden de lectura, los
archivos de un proyecto. Se incrusta en la clase mediante un iframe y sigue el tema
claro u oscuro de la página que lo contiene. Los colores y las fuentes replican los
tokens del diseño del sitio (`_styles-2b.scss`, `nm-light.theme` y `nm-dark.theme`).
"""

import io
import json
import sys
import zipfile
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parents[1]

KEDRO_CLASS = (
    SITE_ROOT
    / "clases"
    / "machine-learning"
    / "orquestacion-despliegue-y-monitoreo"
    / "empaquetado-de-proyectos-con-kedro"
    / "introduccion-a-kedro"
)

KEDRO_CLASS_2 = KEDRO_CLASS.parent / "configuracion-catalogo-y-pipelines"
KEDRO_CLASS_3 = KEDRO_CLASS.parent / "desarrollo-herramientas-avanzadas-y-despliegue"

DAGSTER_CLASS = (
    SITE_ROOT
    / "clases"
    / "machine-learning"
    / "orquestacion-despliegue-y-monitoreo"
    / "orquestacion-de-flujos-con-dagster"
    / "introduccion-a-dagster"
)

DAGSTER_CLASS_2 = DAGSTER_CLASS.parent / "construccion-automatizacion-y-operacion-con-dagster"
DAGSTER_CLASS_3 = DAGSTER_CLASS.parent / "registro-depuracion-y-pruebas-con-dagster"

PYDANTIC_CLASS_3 = (
    SITE_ROOT
    / "clases"
    / "machine-learning"
    / "orquestacion-despliegue-y-monitoreo"
    / "validacion-de-datos-con-pydantic"
    / "proyecto-integrado-con-kedro-dagster-y-pydantic"
)

# Cada explorador declara la carpeta del proyecto, el archivo de salida, el enlace de
# regreso y los archivos en orden de lectura: (etapa, ruta relativa, descripción).
EXPLORERS = [
    {
        "project_root": KEDRO_CLASS / "pillar-collapse",
        "output": KEDRO_CLASS / "codigo" / "index.html",
        "archive": KEDRO_CLASS / "pillar-collapse.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Kedro",
        "title": "pillar-collapse",
        "subtitle": "De la configuración a las pruebas, en orden de lectura.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Metadatos del paquete, dependencias y la sección [tool.kedro], que "
                "identifica la carpeta como un proyecto Kedro.",
            ),
            (
                "Proyecto",
                "README.md",
                "Instrucciones de instalación, datos y ejecución para quien recibe el "
                "proyecto.",
            ),
            (
                "Configuración",
                "conf/base/catalog.yml",
                "El catálogo de datos: Nombre, tipo y ubicación de cada dataset que se "
                "guarda en disco.",
            ),
            (
                "Configuración",
                "conf/base/parameters_data_processing.yml",
                "Parámetros del pipeline de procesamiento.",
            ),
            (
                "Configuración",
                "conf/base/parameters_data_science.yml",
                "Parámetros del modelo: Características, respuesta, partición y "
                "regularización.",
            ),
            (
                "Configuración",
                "conf/logging.yml",
                "Formato y nivel de los mensajes que imprime Kedro durante una ejecución.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/settings.py",
                "Ajustes del proyecto: Cargador de configuración y ambientes por defecto.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/pipeline_registry.py",
                "Registro de pipelines: Descubre los pipelines del paquete y arma el "
                "pipeline por defecto.",
            ),
            (
                "Procesamiento",
                "src/pillar_collapse/pipelines/data_processing/nodes.py",
                "Funciones puras que validan la tabla cruda y crean las características "
                "derivadas.",
            ),
            (
                "Procesamiento",
                "src/pillar_collapse/pipelines/data_processing/pipeline.py",
                "Conecta los nodos de procesamiento con los datasets del catálogo.",
            ),
            (
                "Ciencia de datos",
                "src/pillar_collapse/pipelines/data_science/nodes.py",
                "Partición estratificada, entrenamiento, evaluación y predicción.",
            ),
            (
                "Ciencia de datos",
                "src/pillar_collapse/pipelines/data_science/pipeline.py",
                "Conecta los nodos de ciencia de datos con el catálogo y los parámetros.",
            ),
            (
                "Pruebas",
                "tests/pipelines/data_processing/test_nodes.py",
                "Pruebas unitarias de los nodos de procesamiento con una tabla mínima.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Datos, credenciales y configuración "
                "local.",
            ),
        ],
    },
    {
        "project_root": KEDRO_CLASS_2 / "pillar-collapse",
        "output": KEDRO_CLASS_2 / "codigo" / "index.html",
        "archive": KEDRO_CLASS_2 / "pillar-collapse.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Kedro",
        "title": "pillar-collapse (versión modular)",
        "subtitle": "Configuración por capas, catálogo con plantillas y pipelines modulares.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Metadatos del paquete y sus dependencias, ahora con el conector de "
                "consultas SQL.",
            ),
            (
                "Proyecto",
                "README.md",
                "Instalación, creación de la base de datos, credenciales y comandos de "
                "ejecución.",
            ),
            (
                "Configuración",
                "conf/base/globals.yml",
                "Valores compartidos por todos los archivos: La semilla y las carpetas de "
                "cada capa de datos.",
            ),
            (
                "Configuración",
                "conf/base/catalog.yml",
                "El catálogo: Plantillas con anclas de YAML, una consulta SQL con "
                "credenciales, caché, versionado y patrones de datasets.",
            ),
            (
                "Configuración",
                "conf/base/parameters_data_processing.yml",
                "Parámetros del pipeline de procesamiento.",
            ),
            (
                "Configuración",
                "conf/base/parameters_data_science.yml",
                "Partición compartida y un bloque de opciones por modelo, uno por "
                "namespace.",
            ),
            (
                "Configuración",
                "conf/base/parameters_reporting.yml",
                "Métrica con la que se ordena la comparación de modelos.",
            ),
            (
                "Configuración",
                "conf/dev/parameters_data_science.yml",
                "Ambiente de desarrollo: Sólo declara lo que cambia respecto de base.",
            ),
            (
                "Configuración",
                "conf/logging.yml",
                "Formato y nivel de los mensajes que imprime Kedro durante una ejecución.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/settings.py",
                "Ajustes del proyecto: Ambientes y estrategia de fusión de los "
                "parámetros.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/pipeline_registry.py",
                "Registro explícito de pipelines, incluidos los pipelines compuestos.",
            ),
            (
                "Procesamiento",
                "src/pillar_collapse/pipelines/data_processing/nodes.py",
                "Funciones puras que validan la tabla cruda y crean las características "
                "derivadas.",
            ),
            (
                "Procesamiento",
                "src/pillar_collapse/pipelines/data_processing/pipeline.py",
                "Pipeline de procesamiento, con la etiqueta preprocessing.",
            ),
            (
                "Ciencia de datos",
                "src/pillar_collapse/pipelines/data_science/nodes.py",
                "Partición, entrenamiento de cualquier estimador declarado en la "
                "configuración, evaluación y predicción.",
            ),
            (
                "Ciencia de datos",
                "src/pillar_collapse/pipelines/data_science/pipeline.py",
                "Una partición compartida y un pipeline modular instanciado una vez por "
                "modelo, cada uno en su namespace.",
            ),
            (
                "Reporte",
                "src/pillar_collapse/pipelines/reporting/nodes.py",
                "Une las métricas de los modelos en una tabla comparativa.",
            ),
            (
                "Reporte",
                "src/pillar_collapse/pipelines/reporting/pipeline.py",
                "Lee las métricas de cada namespace mediante un diccionario de entradas.",
            ),
            (
                "Pruebas",
                "tests/pipelines/data_processing/test_nodes.py",
                "Pruebas unitarias de los nodos de procesamiento con una tabla mínima.",
            ),
            (
                "Pruebas",
                "tests/pipelines/data_science/test_pipeline.py",
                "Pruebas de la estructura del pipeline modular: Namespaces, partición "
                "compartida y prefijos de parámetros.",
            ),
            (
                "Proyecto",
                "scripts/create_geotechnical_db.py",
                "Crea la base de datos SQLite de pilares a partir del archivo CSV.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Datos, credenciales y configuración "
                "local.",
            ),
        ],
    },
    {
        "project_root": KEDRO_CLASS_3 / "pillar-collapse",
        "output": KEDRO_CLASS_3 / "codigo" / "index.html",
        "archive": KEDRO_CLASS_3 / "pillar-collapse.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Kedro",
        "title": "pillar-collapse (desarrollo y despliegue)",
        "subtitle": "Hooks, un dataset personalizado, inferencia y pruebas automáticas.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Dependencias del paquete, ahora con el servidor HTTP y MLflow, y la "
                "configuración de pytest y ruff.",
            ),
            (
                "Proyecto",
                "README.md",
                "Instalación, datos, credenciales y los comandos de ejecución y de desarrollo.",
            ),
            (
                "Configuración",
                "conf/base/catalog.yml",
                "El catálogo, con los pilares nuevos y el mapa de riesgo escrito por el dataset "
                "personalizado.",
            ),
            (
                "Configuración",
                "conf/base/mlflow.yml",
                "Configuración propia del seguimiento de experimentos, que lee el hook de "
                "MLflow.",
            ),
            (
                "Configuración",
                "conf/base/parameters_inference.yml",
                "Umbral de probabilidad desde el cual un pilar es prioritario.",
            ),
            (
                "Configuración",
                "conf/base/parameters_data_science.yml",
                "Partición compartida y un bloque de opciones por modelo, uno por namespace.",
            ),
            (
                "Configuración",
                "conf/logging.yml",
                "Niveles de logging por módulo, con el logger del ciclo de vida y MLflow "
                "silenciado.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/settings.py",
                "Registro de los hooks y patrón propio para la configuración de MLflow.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/pipeline_registry.py",
                "Registro de pipelines, con el nuevo pipeline de inferencia.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/hooks.py",
                "Tres grupos de hooks: Tiempos de cada nodo, trazas del ciclo de vida y "
                "registro en MLflow.",
            ),
            (
                "Paquete",
                "src/pillar_collapse/datasets/geojson_points.py",
                "Dataset personalizado que guarda una tabla de puntos como un mapa GeoJSON.",
            ),
            (
                "Procesamiento",
                "src/pillar_collapse/pipelines/data_processing/nodes.py",
                "Validación de la tabla cruda y creación de las características derivadas.",
            ),
            (
                "Ciencia de datos",
                "src/pillar_collapse/pipelines/data_science/nodes.py",
                "Partición, entrenamiento, evaluación y predicción.",
            ),
            (
                "Ciencia de datos",
                "src/pillar_collapse/pipelines/data_science/pipeline.py",
                "Pipeline modular instanciado una vez por modelo, cada uno en su namespace.",
            ),
            (
                "Inferencia",
                "src/pillar_collapse/pipelines/inference/nodes.py",
                "Recepción de los pilares nuevos y cálculo de su probabilidad de daño y "
                "prioridad.",
            ),
            (
                "Inferencia",
                "src/pillar_collapse/pipelines/inference/pipeline.py",
                "Pipeline de inferencia, que reutiliza la creación de características del "
                "entrenamiento.",
            ),
            (
                "Pruebas",
                "tests/datasets/test_geojson_points.py",
                "Pruebas del dataset personalizado con archivos temporales.",
            ),
            (
                "Pruebas",
                "tests/pipelines/inference/test_nodes.py",
                "Pruebas de los nodos de inferencia con un clasificador de prueba y casos "
                "parametrizados.",
            ),
            (
                "Pruebas",
                "tests/pipelines/data_processing/test_nodes.py",
                "Pruebas unitarias de los nodos de procesamiento.",
            ),
            (
                "Pruebas",
                "tests/pipelines/data_science/test_pipeline.py",
                "Pruebas de la estructura del pipeline modular.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Datos, credenciales, configuración local y "
                "la base de MLflow.",
            ),
        ],
    },
    {
        "project_root": DAGSTER_CLASS / "p80-soft-sensor",
        "output": DAGSTER_CLASS / "codigo" / "index.html",
        "archive": DAGSTER_CLASS / "p80-soft-sensor.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Dagster",
        "title": "p80-soft-sensor",
        "subtitle": "De las funciones puras a la programación diaria, en orden de lectura.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Metadatos del paquete, dependencias y la sección [tool.dg], que "
                "identifica la carpeta como un proyecto de Dagster.",
            ),
            (
                "Proyecto",
                "README.md",
                "Instrucciones de instalación, datos y ejecución para quien recibe el "
                "proyecto.",
            ),
            (
                "Lógica",
                "src/p80_soft_sensor/soft_sensor.py",
                "Funciones puras del sensor: Variables, bloques de 2 h, limpieza de "
                "la etiqueta, tabla diaria y ajuste del modelo.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/definitions.py",
                "Punto de entrada: Carga todas las definiciones de la carpeta defs/.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/resources.py",
                "Recurso de datos de planta y administrador de I/O que guarda cada asset "
                "como pickle.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/assets.py",
                "Configuración tipada y los ocho assets, desde la ingesta hasta la "
                "estimación cada 2 h.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/checks.py",
                "Los cuatro chequeos de calidad sobre la etiqueta, los bloques y el modelo.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/schedules.py",
                "Job que materializa todos los assets y su programación diaria a las "
                "19:30.",
            ),
            (
                "Pruebas",
                "tests/test_soft_sensor.py",
                "Pruebas unitarias de las funciones puras del sensor.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Entornos, cachés, datos y resultados "
                "locales.",
            ),
        ],
    },
    {
        "project_root": DAGSTER_CLASS_2 / "p80-soft-sensor",
        "output": DAGSTER_CLASS_2 / "codigo" / "index.html",
        "archive": DAGSTER_CLASS_2 / "p80-soft-sensor.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Dagster",
        "title": "p80-soft-sensor (particiones y automatización)",
        "subtitle": "De las fuentes externas a los sensores, en orden de lectura.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Metadatos del paquete, dependencias y la sección [tool.dg], que declara "
                "también el módulo de componentes propios.",
            ),
            (
                "Proyecto",
                "README.md",
                "Pasos para preparar las fuentes, fijar las variables de entorno, cargar "
                "la historia y levantar la interfaz.",
            ),
            (
                "Proyecto",
                ".env.example",
                "Plantilla de las variables de entorno con la ubicación del historizador "
                "y de la carpeta del laboratorio.",
            ),
            (
                "Proyecto",
                "dagster_home/dagster.yaml",
                "Configuración de la instancia: Cola de corridas, límite de los pools y "
                "monitoreo de corridas.",
            ),
            (
                "Datos",
                "scripts/prepare_data.py",
                "Carga las señales horarias en una base SQLite y reparte los ensayos en "
                "un archivo por día.",
            ),
            (
                "Lógica",
                "src/p80_soft_sensor/soft_sensor.py",
                "Funciones puras del sensor: Variables, bloques de 2 h, limpieza de la "
                "etiqueta, tabla diaria y ajuste del modelo.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/definitions.py",
                "Punto de entrada: Carga todas las definiciones de la carpeta defs/.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/partitions.py",
                "Particiones diarias en la zona horaria de la planta.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/resources.py",
                "Recursos del historizador y de la carpeta del laboratorio, y el "
                "administrador de I/O que guarda un archivo por partición.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/ingestion.py",
                "Assets de ingesta: Señales horarias particionadas por día y ensayos del "
                "laboratorio.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/processing.py",
                "Bloques de 2 h por día y etiqueta diaria, con su configuración.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/modeling.py",
                "Tabla de entrenamiento, modelo, evaluación y estimaciones, con sus "
                "condiciones de automatización.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/checks.py",
                "Los cuatro chequeos de calidad sobre los ensayos, la etiqueta, la tabla "
                "y el modelo.",
            ),
            (
                "Componentes",
                "src/p80_soft_sensor/components/signal_range_checks.py",
                "Componente que crea un chequeo de rango por señal a partir de un YAML.",
            ),
            (
                "Componentes",
                "src/p80_soft_sensor/defs/quality/defs.yaml",
                "Uso del componente: Los rangos plausibles de cuatro señales del "
                "historizador.",
            ),
            (
                "Automatización",
                "src/p80_soft_sensor/defs/jobs.py",
                "Jobs de ingesta y la programación diaria construida desde las "
                "particiones.",
            ),
            (
                "Automatización",
                "src/p80_soft_sensor/defs/sensors.py",
                "Sensor de la carpeta del laboratorio, sensor de assets de la ficha y "
                "sensor de automatización.",
            ),
            (
                "Automatización",
                "src/p80_soft_sensor/defs/reporting.py",
                "Job de ops que escribe la ficha del modelo.",
            ),
            (
                "Pruebas",
                "tests/test_soft_sensor.py",
                "Pruebas unitarias de las funciones puras del sensor.",
            ),
            (
                "Pruebas",
                "tests/test_resources.py",
                "Pruebas del administrador de I/O particionado y del sensor de archivos.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Entornos, cachés, variables de "
                "entorno, datos e historial local.",
            ),
        ],
    },
    {
        "project_root": DAGSTER_CLASS_3 / "p80-soft-sensor",
        "output": DAGSTER_CLASS_3 / "codigo" / "index.html",
        "archive": DAGSTER_CLASS_3 / "p80-soft-sensor.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Dagster",
        "title": "p80-soft-sensor (registro, depuración y pruebas)",
        "subtitle": "Del registro de eventos a los contratos de datos, en orden de lectura.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Metadatos del paquete, dependencias y la sección [tool.dg], que declara "
                "también el módulo de componentes propios.",
            ),
            (
                "Proyecto",
                "README.md",
                "Pasos para preparar las fuentes, cargar la historia, ejecutar el job de "
                "chequeos y correr las pruebas.",
            ),
            (
                "Proyecto",
                ".env.example",
                "Plantilla de las variables de entorno con la ubicación del historizador "
                "y de la carpeta del laboratorio.",
            ),
            (
                "Proyecto",
                "dagster_home/dagster.yaml",
                "Configuración de la instancia: Cola de corridas, pools y el registro de "
                "Python, con el archivo de advertencias para operación.",
            ),
            (
                "Datos",
                "scripts/prepare_data.py",
                "Carga las señales horarias en una base SQLite y reparte los ensayos en "
                "un archivo por día.",
            ),
            (
                "Lógica",
                "src/p80_soft_sensor/soft_sensor.py",
                "Funciones puras del sensor, con un logger de Python que no conoce a "
                "Dagster.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/definitions.py",
                "Punto de entrada: Carga todas las definiciones de la carpeta defs/.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/partitions.py",
                "Particiones diarias en la zona horaria de la planta.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/resources.py",
                "Recursos del historizador (en modo de sólo lectura) y del laboratorio, y "
                "el administrador de I/O particionado.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/ingestion.py",
                "Assets de ingesta, con el esquema de columnas de los ensayos como "
                "metadato.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/processing.py",
                "Bloques de 2 h por día, con una advertencia por cada día sin "
                "operación, y etiqueta diaria.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/modeling.py",
                "Tabla de entrenamiento, modelo, evaluación y estimaciones, con sus "
                "condiciones de automatización.",
            ),
            (
                "Definiciones",
                "src/p80_soft_sensor/defs/checks.py",
                "Los cuatro chequeos de calidad sobre los ensayos, la etiqueta, la tabla "
                "y el modelo.",
            ),
            (
                "Contratos",
                "src/p80_soft_sensor/defs/contracts/p80_lab_assays.yaml",
                "Contrato de los ensayos: Columnas acordadas, tipos lógicos y campos "
                "obligatorios.",
            ),
            (
                "Contratos",
                "src/p80_soft_sensor/defs/contracts.py",
                "Chequeo bloqueante que compara los ensayos con su contrato, y chequeo "
                "de cambios de esquema.",
            ),
            (
                "Componentes",
                "src/p80_soft_sensor/components/signal_range_checks.py",
                "Componente que crea un chequeo de rango por señal a partir de un YAML.",
            ),
            (
                "Componentes",
                "src/p80_soft_sensor/defs/quality/defs.yaml",
                "Uso del componente: Los rangos plausibles de cuatro señales del "
                "historizador.",
            ),
            (
                "Automatización",
                "src/p80_soft_sensor/defs/jobs.py",
                "Jobs de ingesta, el job que evalúa sólo los chequeos de los ensayos y la "
                "programación diaria.",
            ),
            (
                "Automatización",
                "src/p80_soft_sensor/defs/sensors.py",
                "Sensor de la carpeta del laboratorio, sensor de assets de la ficha y "
                "sensor de automatización.",
            ),
            (
                "Automatización",
                "src/p80_soft_sensor/defs/reporting.py",
                "Job de ops que escribe la ficha del modelo.",
            ),
            (
                "Pruebas",
                "tests/test_soft_sensor.py",
                "Pruebas unitarias de las funciones puras del sensor.",
            ),
            (
                "Pruebas",
                "tests/test_resources.py",
                "Pruebas del administrador de I/O particionado y del sensor de archivos.",
            ),
            (
                "Pruebas",
                "tests/test_assets.py",
                "Pruebas de assets, ops, configuraciones y del job particionado, con un "
                "historizador de prueba.",
            ),
            (
                "Pruebas",
                "tests/test_checks.py",
                "Pruebas del contrato y de los chequeos con tablas construidas a mano.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Entornos, cachés, variables de "
                "entorno, datos e historial local.",
            ),
        ],
    },
    {
        "project_root": PYDANTIC_CLASS_3 / "p80-soft-sensor",
        "output": PYDANTIC_CLASS_3 / "codigo" / "index.html",
        "archive": PYDANTIC_CLASS_3 / "p80-soft-sensor.zip",
        "back_href": "../",
        "back_label": "Volver a la clase",
        "eyebrow": "Proyecto Kedro, Dagster y Pydantic",
        "title": "p80-soft-sensor (proyecto integrado)",
        "subtitle": "Del contrato de datos a la puerta de calidad, en orden de lectura.",
        "steps": [
            (
                "Proyecto",
                "pyproject.toml",
                "Metadatos del paquete, dependencias y las secciones [tool.kedro] y "
                "[tool.dg], con las que Kedro y Dagster reconocen el mismo proyecto.",
            ),
            (
                "Proyecto",
                "README.md",
                "Instrucciones de instalación, datos y ejecución con Kedro y con Dagster.",
            ),
            (
                "Contratos",
                "src/p80_soft_sensor/contracts.py",
                "Todos los contratos de Pydantic: Lecturas y ensayos que entran, "
                "parámetros de cada corrida, estimaciones y ficha del modelo que salen.",
            ),
            (
                "Configuración",
                "conf/base/catalog.yml",
                "El catálogo de datos, con las capas de Kedro de los datos crudos a los "
                "reportes.",
            ),
            (
                "Configuración",
                "conf/base/parameters.yml",
                "Parámetros de las variables, de la etiqueta y del entrenamiento, que los "
                "nodos validan con Pydantic antes de usarlos.",
            ),
            (
                "Configuración",
                "src/p80_soft_sensor/settings.py",
                "Fusión suave de parámetros, para que un parámetro de ejecución cambie sólo "
                "las claves que declara.",
            ),
            (
                "Lógica",
                "src/p80_soft_sensor/soft_sensor.py",
                "La lógica del sensor, independiente de Kedro y de Dagster: Variables por "
                "bloque, limpieza de la etiqueta, tabla diaria y red elástica.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/data_validation/nodes.py",
                "Nodos que hacen cumplir los contratos de entrada y reportan cada rechazo "
                "con su motivo.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/data_validation/pipeline.py",
                "Pipeline de validación del historizador y del laboratorio.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/feature_engineering/nodes.py",
                "Nodos de bloques de operación, etiqueta diaria y tabla de entrenamiento.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/feature_engineering/pipeline.py",
                "Pipeline de ingeniería de variables.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/training/nodes.py",
                "Ajuste, evaluación frente a la persistencia y ficha del modelo validada.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/training/pipeline.py",
                "Pipeline de entrenamiento.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/inference/nodes.py",
                "Estimación por bloque, validada contra su contrato antes de entregarse.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipelines/inference/pipeline.py",
                "Pipeline de inferencia.",
            ),
            (
                "Pipelines",
                "src/p80_soft_sensor/pipeline_registry.py",
                "Registro de las cuatro etapas y del ciclo completo como pipeline por "
                "defecto.",
            ),
            (
                "Orquestación",
                "src/p80_soft_sensor/definitions.py",
                "Punto de entrada de Dagster, que carga la carpeta defs.",
            ),
            (
                "Orquestación",
                "src/p80_soft_sensor/defs/resources.py",
                "El recurso que conecta Dagster con Kedro: Abre una sesión para correr un "
                "pipeline o leer un dataset.",
            ),
            (
                "Orquestación",
                "src/p80_soft_sensor/defs/assets.py",
                "Un asset por etapa del ciclo, materializado con el pipeline de Kedro "
                "correspondiente.",
            ),
            (
                "Orquestación",
                "src/p80_soft_sensor/defs/checks.py",
                "Chequeos de calidad de las fuentes y la puerta de calidad bloqueante del "
                "modelo.",
            ),
            (
                "Orquestación",
                "src/p80_soft_sensor/defs/jobs.py",
                "Job del ciclo completo y su programación semanal.",
            ),
            (
                "Orquestación",
                "dagster_home/dagster.yaml",
                "Configuración de la instancia local, que captura el logger de los nodos.",
            ),
            (
                "Datos",
                "scripts/prepare_data.py",
                "Prepara la exportación del historizador y la carpeta del laboratorio.",
            ),
            (
                "Pruebas",
                "tests/test_contracts.py",
                "Pruebas de los contratos con registros construidos a mano.",
            ),
            (
                "Pruebas",
                "tests/test_definitions.py",
                "Pruebas de las definiciones de Dagster y de la puerta de calidad.",
            ),
            (
                "Proyecto",
                ".gitignore",
                "Lo que nunca entra al repositorio: Cachés, datos, historial local y "
                "configuración local.",
            ),
        ],
    },
]

LANGUAGES = {
    ".py": "py",
    ".toml": "toml",
    ".yml": "yml",
    ".yaml": "yml",
    ".md": "md",
}


def write_if_changed(path, text):
    """Escribe sólo si el contenido cambió, para no disparar el observador de Quarto.

    Parámetros:
        path: Ruta del archivo de salida.
        text: Contenido que se desea escribir.

    Retorna:
        True si el archivo se escribió.
    """
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def collect_steps(explorer):
    """Lee los archivos del recorrido en el orden declarado.

    Parámetros:
        explorer: Diccionario de configuración de un explorador.

    Retorna:
        Lista de pasos con su etapa, ruta, descripción, lenguaje y contenido.
    """
    steps = []
    for index_i, (section_i, relative_path_i, description_i) in enumerate(
        explorer["steps"],
        start=1,
    ):
        source_path_i = explorer["project_root"] / relative_path_i
        if not source_path_i.is_file():
            raise FileNotFoundError(f"Falta un archivo del explorador: {source_path_i}")
        steps.append(
            {
                "id": f"paso-{index_i:02d}",
                "section": section_i,
                "path": relative_path_i,
                "description": description_i,
                "language": LANGUAGES.get(source_path_i.suffix, "text"),
                "source": source_path_i.read_text(encoding="utf-8"),
            }
        )
    return steps


TEMPLATE = r"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Recorrido del código: __TITLE__</title>
<style>
@font-face{font-family:"Ubuntu";src:url("/fonts/Ubuntu-Bold.woff2") format("woff2");font-weight:700;font-display:swap}
@font-face{font-family:"Ubuntu Mono";src:url("/fonts/UbuntuMono-Regular.woff2") format("woff2");font-weight:400;font-display:swap;size-adjust:112%}
@font-face{font-family:"Ubuntu Mono";src:url("/fonts/UbuntuMono-Bold.woff2") format("woff2");font-weight:700;font-display:swap;size-adjust:112%}
:root{--bg:#ffffff;--side:#f7f8fa;--text:#16192a;--muted:#5d6475;--line:#e5e7ec;--ink:#000080;--hover:#eceff5;--code-bg:#f6f7f9;--code-text:#1f2430;
--t-comment:#6a7385;--t-keyword:#000080;--t-string:#00796b;--t-number:#9c5b00;--t-builtin:#2B44A8;--t-key:#2B44A8;--t-op:#525a6b}
html[data-theme="dark"]{--bg:#181b20;--side:#13161a;--text:#e5e8ee;--muted:#9aa2b2;--line:#2a2f37;--ink:#b9c6ff;--hover:#252a31;--code-bg:#111418;--code-text:#dde1e8;
--t-comment:#7c8597;--t-keyword:#9fb0ff;--t-string:#5cc4b5;--t-number:#e0b25a;--t-builtin:#a9b9ff;--t-key:#a9b9ff;--t-op:#aab1bf}
*{box-sizing:border-box}html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
button,input{font:inherit;color:inherit}
.mono{font-family:"Ubuntu Mono",ui-monospace,Consolas,monospace}
.label{font:700 11px/1.2 "Ubuntu Mono",ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.app{display:grid;grid-template-columns:minmax(240px,300px) 1fr;height:100vh;overflow:hidden}
aside{display:flex;flex-direction:column;min-height:0;border-right:1px solid var(--line);background:var(--side)}
.brand{padding:16px 16px 12px;border-bottom:1px solid var(--line)}
.back{display:inline-block;margin-bottom:10px;color:var(--ink);font-size:13px;text-decoration:none}
.back:hover{text-decoration:underline}
h1{margin:4px 0 4px;font:700 19px/1.25 "Ubuntu",system-ui,sans-serif;color:var(--text)}
.brand p{margin:0;color:var(--muted);font-size:13px}
.search{padding:10px 12px;border-bottom:1px solid var(--line)}
.search input{width:100%;padding:7px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg)}
nav{flex:1 1 0;min-height:0;overflow-y:auto;padding:6px 8px}
.group{margin:10px 8px 4px}
.step{display:grid;grid-template-columns:24px 1fr;gap:6px;width:100%;margin:1px 0;padding:6px 8px;border:0;border-left:2px solid transparent;border-radius:0 4px 4px 0;background:transparent;text-align:left;cursor:pointer;font-size:13px}
.step:hover{background:var(--hover)}
.step.active{border-left-color:var(--ink);background:var(--hover);color:var(--ink)}
.step .num{color:var(--muted)}
.step .file{overflow-wrap:anywhere}
main{display:flex;flex-direction:column;min-width:0;min-height:0}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;padding:14px 20px;border-bottom:1px solid var(--line)}
header h2{margin:3px 0 4px;font:700 17px/1.3 "Ubuntu Mono",ui-monospace,monospace;overflow-wrap:anywhere;color:var(--text)}
header p{margin:0;color:var(--muted);font-size:14px}
.counter{flex:none;padding:3px 8px;border:1px solid var(--line);border-radius:4px}
.code-wrap{flex:1;min-height:0;overflow:auto;background:var(--code-bg)}
pre{margin:0;padding:18px 20px;min-width:max-content}
code{font:14px/1.6 "Ubuntu Mono",ui-monospace,Consolas,monospace;color:var(--code-text);tab-size:4}
.tok-comment{color:var(--t-comment);font-style:italic}.tok-keyword{color:var(--t-keyword);font-weight:700}.tok-string{color:var(--t-string)}
.tok-number{color:var(--t-number)}.tok-builtin{color:var(--t-builtin)}.tok-key{color:var(--t-key)}.tok-heading{color:var(--t-keyword);font-weight:700}
.tok-markup{color:var(--t-string)}.tok-operator{color:var(--t-op)}
footer{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 16px;border-top:1px solid var(--line)}
.actions{display:flex;gap:6px}
footer button{padding:5px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg);cursor:pointer;font-size:13px}
footer button:hover:not(:disabled){border-color:var(--ink);color:var(--ink)}
footer button:disabled{opacity:.4;cursor:default}
@media(max-width:760px){.app{grid-template-columns:1fr;grid-template-rows:auto 1fr}aside{border-right:0;border-bottom:1px solid var(--line)}
.brand p,.search,.group,.hint{display:none}nav{display:flex;gap:4px;overflow-x:auto;overflow-y:hidden;padding:6px 8px}
.step{flex:none;width:auto;max-width:240px;border-left:0;border-bottom:2px solid transparent;border-radius:4px 4px 0 0}.step.active{border-bottom-color:var(--ink)}
header{padding:10px 14px}header p{display:none}pre{padding:14px}}
</style>
</head>
<body>
<div class="app">
<aside>
<div class="brand"><a class="back" href="__BACK_HREF__" target="_top">← __BACK_LABEL__</a>
<div class="label">__EYEBROW__</div><h1>__TITLE__</h1><p>__SUBTITLE__</p></div>
<div class="search"><input id="search" type="search" placeholder="Buscar archivo o etapa…" aria-label="Buscar archivo o etapa"></div>
<nav id="steps" aria-label="Archivos del proyecto"></nav>
</aside>
<main>
<header><div><div class="label" id="section"></div><h2 id="path"></h2><p id="description"></p></div><span class="counter label" id="counter"></span></header>
<div class="code-wrap"><pre><code id="source"></code></pre></div>
<footer><span class="hint label">Usa ← y → para avanzar</span><div class="actions"><button id="copy">Copiar</button><button id="previous">← Anterior</button><button id="next">Siguiente →</button></div></footer>
</main>
</div>
<script>
const FILES=__PAYLOAD__;
function syncTheme(){try{document.documentElement.dataset.theme=parent.document.body.classList.contains('quarto-dark')?'dark':'light'}catch(e){}}
syncTheme();try{new MutationObserver(syncTheme).observe(parent.document.body,{attributes:true,attributeFilter:['class']})}catch(e){}
const nav=document.getElementById('steps'),source=document.getElementById('source'),search=document.getElementById('search');let current=0;
function esc(v){return v.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function decorate(v,re){let out='',last=0,m;while((m=re.exec(v))!==null){out+=esc(v.slice(last,m.index));const kind=Object.entries(m.groups||{}).find(([,c])=>c!==undefined)?.[0]||'operator';out+=`<span class="tok-${kind}">${esc(m[0])}</span>`;last=m.index+m[0].length;if(m[0].length===0)re.lastIndex++}return out+esc(v.slice(last))}
function highlight(v,lang){
if(lang==='py')return decorate(v,/(?<string>"{3}[\s\S]*?"{3}|'{3}[\s\S]*?'{3}|f?"(?:\\.|[^"\\\n])*"|f?'(?:\\.|[^'\\\n])*')|(?<comment>#[^\n]*)|(?<keyword>\b(?:and|as|assert|break|class|continue|def|elif|else|except|finally|for|from|if|import|in|is|lambda|not|or|pass|raise|return|try|while|with|yield)\b)|(?<builtin>\b(?:True|False|None|bool|dict|float|int|list|str|tuple|print|len|enumerate)\b)|(?<number>\b\d+(?:\.\d+)?\b)/g);
if(lang==='md')return decorate(v,/(?<heading>^#{1,6}\s.*$)|(?<markup>^\s*```.*$|`[^`\n]+`)/gm);
if(lang==='yml'||lang==='toml')return decorate(v,/(?<comment>#[^\n]*)|(?<string>"(?:\\.|[^"\\\n])*"|'[^'\n]*')|(?<key>^[ \t]*\[[^\]\n]+\]|^[ \t]*[A-Za-z_][\w.-]*(?=\s*[:=]))|(?<keyword>\b(?:true|false|null|True|False)\b)|(?<number>\b\d+(?:\.\d+)?\b)/gm);
if(lang==='text')return decorate(v,/(?<comment>#[^\n]*)/g);
return esc(v)}
function visible(){const q=search.value.trim().toLowerCase();return FILES.map((f,i)=>i).filter(i=>{const f=FILES[i];return !q||`${f.section} ${f.path} ${f.description}`.toLowerCase().includes(q)})}
function renderNav(){nav.innerHTML='';let group=null;visible().forEach(i=>{const f=FILES[i];if(f.section!==group){group=f.section;const g=document.createElement('div');g.className='group label';g.textContent=group;nav.appendChild(g)}
const b=document.createElement('button');b.className='step'+(i===current?' active':'');b.innerHTML=`<span class="num mono">${String(i+1).padStart(2,'0')}</span><span class="file mono">${esc(f.path)}</span>`;b.onclick=()=>show(i);nav.appendChild(b)})}
function show(i){current=Math.max(0,Math.min(FILES.length-1,i));const f=FILES[current];
document.getElementById('section').textContent=f.section;document.getElementById('path').textContent=f.path;document.getElementById('description').textContent=f.description;
document.getElementById('counter').textContent=`${current+1} de ${FILES.length}`;source.innerHTML=highlight(f.source,f.language);
document.getElementById('previous').disabled=current===0;document.getElementById('next').disabled=current===FILES.length-1;
history.replaceState(null,'','#'+f.id);renderNav();document.querySelector('.code-wrap').scrollTop=0;revealActive()}
// Desplazamos sólo la lista de archivos: scrollIntoView() también movería la página que contiene el explorador.
function revealActive(){const a=nav.querySelector('.step.active');if(!a)return;const n=nav.getBoundingClientRect(),r=a.getBoundingClientRect();if(r.top<n.top)nav.scrollTop+=r.top-n.top;else if(r.bottom>n.bottom)nav.scrollTop+=r.bottom-n.bottom;if(r.left<n.left)nav.scrollLeft+=r.left-n.left;else if(r.right>n.right)nav.scrollLeft+=r.right-n.right}
search.oninput=renderNav;document.getElementById('previous').onclick=()=>show(current-1);document.getElementById('next').onclick=()=>show(current+1);
document.getElementById('copy').onclick=async e=>{try{await navigator.clipboard.writeText(FILES[current].source);const o=e.target.textContent;e.target.textContent='Copiado';setTimeout(()=>e.target.textContent=o,1200)}catch(err){}};
document.addEventListener('keydown',e=>{if(e.target===search)return;if(e.key==='ArrowLeft')show(current-1);if(e.key==='ArrowRight')show(current+1)});
const start=FILES.findIndex(f=>'#'+f.id===location.hash);show(start>=0?start:0);
</script>
</body>
</html>
"""


def build_html(explorer, steps):
    """Inserta la configuración y los archivos en la plantilla del explorador.

    Parámetros:
        explorer: Diccionario de configuración de un explorador.
        steps: Pasos leídos por `collect_steps()`.

    Retorna:
        El documento HTML completo.
    """
    payload = json.dumps(steps, ensure_ascii=False).replace("</", "<\\/")
    replacements = {
        "__TITLE__": explorer["title"],
        "__SUBTITLE__": explorer["subtitle"],
        "__EYEBROW__": explorer["eyebrow"],
        "__BACK_HREF__": explorer["back_href"],
        "__BACK_LABEL__": explorer["back_label"],
        "__PAYLOAD__": payload,
    }
    html = TEMPLATE
    for key_i, value_i in replacements.items():
        html = html.replace(key_i, value_i)
    return html


def build_archive(explorer):
    """Empaqueta el proyecto completo en un archivo zip reproducible.

    Las fechas de los archivos se fijan en un valor constante, de modo que el zip sólo
    cambia cuando cambia su contenido.

    Parámetros:
        explorer: Diccionario de configuración de un explorador.

    Retorna:
        Los bytes del archivo zip.
    """
    root = explorer["project_root"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path_i in sorted(root.rglob("*")):
            if not path_i.is_file() or {".ruff_cache", "__pycache__"}.intersection(path_i.parts):
                continue
            name_i = (Path(root.name) / path_i.relative_to(root)).as_posix()
            info_i = zipfile.ZipInfo(name_i, date_time=(2026, 1, 1, 0, 0, 0))
            info_i.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info_i, path_i.read_bytes())
    return buffer.getvalue()


def main():
    # Quarto exige UTF-8 en la salida de los scripts de pre-render; en una consola de
    # Windows, Python escribiría por defecto en cp1252 y los acentos romperían el render.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    for explorer_i in EXPLORERS:
        if "archive" in explorer_i:
            archive_bytes_i = build_archive(explorer_i)
            archive_path_i = explorer_i["archive"]
            if not archive_path_i.exists() or archive_path_i.read_bytes() != archive_bytes_i:
                archive_path_i.write_bytes(archive_bytes_i)
        steps_i = collect_steps(explorer_i)
        written_i = write_if_changed(explorer_i["output"], build_html(explorer_i, steps_i))
        state_i = "actualizado" if written_i else "sin cambios"
        print(f"code-explorer: {explorer_i['title']} ({len(steps_i)} archivos, {state_i})")


if __name__ == "__main__":
    main()
