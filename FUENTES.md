# Fuentes, transparencia y limitaciones del proyecto

## Coordenadas de la zona
- Urcuquí, Ecuador, aproximadamente **0.41845° N, −78.19477° W**.
- Fuente: https://www.geodatos.net/coordenadas/ecuador/urcuqui
- Zona horaria: **America/Guayaquil (UTC−5)**.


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
