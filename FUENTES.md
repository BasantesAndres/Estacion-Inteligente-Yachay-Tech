# Fuentes, transparencia y limitaciones del proyecto

## Coordenadas de la zona
- Urcuquí, Ecuador, aproximadamente **0.41845° N, −78.19477° W**.
- Fuente: https://www.geodatos.net/coordenadas/ecuador/urcuqui
- Zona horaria: **America/Guayaquil (UTC−5)**.

## Contexto meteorológico 19–25 noviembre de 2026
- Consulta de calendario de máximas y mínimas de temperatura diarias publicado por AccuWeather:
  https://www.accuweather.com/es/ec/urcuqui/123097/november-weather/123097
- Las temperaturas máximas y mínimas se usaron como **anclas regionales orientativas**. Un calendario público no es una estación instrumentada del campus ni proporciona una muestra cada 30 segundos. Algunos valores publicados pueden ser pronósticos o estimaciones de proveedor, no observaciones verificadas.
- La reconstrucción incorpora una curva diurna suavizada, variabilidad autocorrelacionada, aproximación de amanecer (05:55) y atardecer (18:02), humedad y presión referenciales. Los canales de gas y UV analógicos son **perfiles de prueba modelados**.
- Climatología general de Imbabura, alternativa para contrastar rangos: https://es.climate-data.org/america-del-sur/ecuador/provincia-de-imbabura/ibarra-2964/
- Archivo de modelos históricos horarios: https://open-meteo.com/en/docs/historical-weather-api
- Open-Meteo tiene un **retraso de disponibilidad** de varios días para algunas series de reanálisis. El script `actualizar_referencia_openmeteo.py` puede sustituir temperaturas/humedad/presión de referencia por la serie horaria de ese proveedor (luego interpolada a 30 s). Esto tampoco equivale a mediciones físicas cada 30 segundos.

## Variables y procedencias
- `temperatura_c`, `humedad_pct`: desde AM2302 cuando `origen=arduino`; modelos meteorológicos cuando `origen=referencia`.
- `uv_raw`: **cuentas ADC sin calibración** del sensor UV analógico. No convertir directamente en UVI.
- `gas_raw`: **cuentas ADC sin calibración** del módulo MQ. No convertir directamente en CO₂ ppm ni índice de calidad del aire (AQI).
- `uv_indice_referencia`: aproximación regional educativa calculada mediante perfil solar; no es lectura calibrada del sensor.
- `presion_hpa_referencia`: únicamente contextual; los tres módulos actuales no incluyen un barómetro.
- `origen=referencia`: datos reconstruidos/modelados; no capturados por Arduino.
- `origen=arduino`: lecturas verdaderas del hardware recibidas por el puerto serie; se guardan en otra categoría.

## Salud y alarmas
- OMS: se recomienda protección solar cuando UVI ≥ 3; los niveles 6–7 son altos, 8–10 muy altos y 11+ extremos.
  https://www.who.int/news-room/questions-and-answers/item/radiation-the-ultraviolet-%28UV%29-INDEX
- El control de alarma para un **sensor UV sin calibrar** es un **umbral interno configurable en cuentas ADC**, no un límite sanitario cuantificado. Nunca se equipara a UVI ≥ 6 sin calibración.
- El módulo de gas no puede respaldar un aviso formal PM2.5 ni CO₂ ppm sin identificación y calibración adecuadas.
- La MLP aprende etiquetas creadas con recomendaciones preventivas del proyecto, no reglas clínicas aprendidas de pacientes.

## Reproducibilidad
- `python generar_registros.py` reproduce exactamente los 18.280 registros del CSV local usando semilla fija.
- `python importar_csv.py` los carga en las tablas normalizadas SQLite; no borra filas de origen Arduino.
- `python verificar_proyecto.py` ejecuta comprobaciones de datos, relaciones, SQL y modelos.
- Si hay Internet y Open-Meteo ya dispone de todas las fechas, se puede ejecutar `python actualizar_referencia_openmeteo.py` para usar sus anclajes horarios. Se mantiene trazabilidad en `procedencia`.
