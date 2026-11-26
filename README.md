# Estación Ambiental Inteligente | Universidad Yachay Tech

**Materia:** Electrónica  
**Integrantes:** Andres Basantes, Francisco Villareal y Amy Morales  
**Ubicación:** Campus Yachay Tech – Urcuquí, Imbabura, Ecuador  
**Versión:** Portal de clima + IoT Arduino + SQLite + Regresión Lineal + MLPClassifier.

## 🚀 INICIO RÁPIDO — Windows (5 pasos)

1. Instala Python **3.10+** y abre la carpeta del proyecto en **Visual Studio Code**.
2. Abre la terminal en la misma carpeta donde aparece `app.py`.
3. Ejecuta estos comandos completos, en orden:
   ```powershell
   py -3 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   .venv\Scripts\python.exe -m streamlit run app.py
   ```
4. Abre **http://localhost:8501**. El historial ya viene en SQLite, no necesitas importar nada para abrir la interfaz.
5. Accede a **Administración 🔒** con la contraseña local **`Alexander9`**, sólo para la exposición en tu computadora.

**Arranque posterior:** ejecuta `INICIAR_WINDOWS.bat` desde la carpeta descomprimida.

Si Python no reconoce `py`, cambia `py -3` por `python`.

### macOS / Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

## ¿Qué incluye?

- **Portada pública minimalista:** logo de Yachay Tech, clima del campus, reloj digital de Ecuador actualizado cada segundo, selección de fecha y hora, gráficos, alarmas UV y tarjetas ambientales.
- **Historial 19–25 de noviembre 2026:** registros cada 30 s con procedencia explícita en CSV y SQLite, desde jueves 19 15:40 hasta miércoles 25 23:59:30 (**18.280 filas**).
- **Regresión lineal:** pronóstico hora a hora del **26 de noviembre de 2026** (24 filas), más MAE comparado con persistencia (día anterior).
- **Red neuronal MLPClassifier:** recomendaciones dinámicas de hidratación, sombrero, bloqueador, sombra y verificación de calidad del aire, a partir de rangos previstos.
- **Alerta UV:** por UVI de referencia sólo en histórico; en Arduino, por umbral experimental ADC (configurable), sin equipararlo a índice UV calibrado. El botón permite probar el aviso sonoro con permiso del navegador.
- **Panel privado:** autenticación, registro de actividades, filtros, consulta SQL de sólo lectura, `INNER JOIN`, exportaciones, modelos y hardware.
- **Captura real Arduino:** LCD 1602 por I²C `0x3F`, DHT22 en D2, gas A0, UV A1, salida JSON cada 30 s y grabación CSV + JSONL + SQLite.

## ⚠️ Procedencia de la información

El CSV incluido **no contiene 18.280 mediciones hechas por nuestro Arduino**. El historial fue **reconstruido** para estudiar la zona con perfiles matemáticos anclados en datos meteorológicos regionales publicados. Los sensores actuales no miden presión, PM2.5 ni CO₂ ppm. Para evitar interpretaciones incorrectas, el proyecto etiqueta cada origen:

- `referencia`: serie reconstruida para visualización, pruebas y aprendizaje.
- `arduino`: datos obtenidos realmente del hardware, que comienza a registrar cuando conectes el montaje a Python.

En particular, **`uv_raw` y `gas_raw` son señales analógicas ADC 0–1023, no UVI ni AQI certificados**. Revisa [FUENTES.md](FUENTES.md).

## 📁 Organización de carpetas

```text
Yachay_Tech_Estacion_V3/
├─ app.py                             # Interfaz Streamlit pública y login admin
├─ admin_dashboard.py                 # Dashboard privado y laboratorio SQL
├─ db.py                              # Tablas SQLite relacionales, importación y consultas
├─ modelos.py                         # Regresión lineal + red neuronal MLP
├─ generar_registros.py               # Reproducción del historial 30 s
├─ actualizar_referencia_openmeteo.py # Actualización opcional de anclajes horarios
├─ captura_serial.py                  # USB/Serial → CSV/JSONL/SQLite
├─ importar_csv.py                    # CSV → SQLite
├─ verificar_proyecto.py              # Pruebas de integridad
├─ requirements.txt
├─ FUENTES.md
├─ INICIAR_WINDOWS.bat
├─ INICIAR_MAC_LINUX.sh
├─ .streamlit/config.toml
├─ .streamlit/secrets.toml.example
├─ assets/logo_yachay_tech.png
├─ assets/logo_yachay_blanco.png
├─ assets/favicon.png
├─ arduino/estacion_yachay/estacion_yachay.ino
└─ data/
   ├─ registros_meteorologicos_urcuqui.csv
   ├─ estacion_yachay.db
   └─ pronostico_horario_2026-11-26.csv
```

## 1. Consultas SQLite y preparación de datos

La base ya incluye el historial cargado. Si deseas reconstruirla:

```powershell
.venv\Scripts\python.exe importar_csv.py
.venv\Scripts\python.exe verificar_proyecto.py
```

Tablas:
- `estaciones` (ubicación e identidad).
- `sensores` (nombre y unidades).
- `mediciones` (fecha y hora exacta, procedencia, estación).
- `lecturas` (variable y valor, relacionadas por clave foránea).

Consulta de máximos UV y temperatura simultánea:

```sql
SELECT m.timestamp_local, uv.valor AS uv_raw, t.valor AS temperatura_c
FROM mediciones m
INNER JOIN lecturas uv ON uv.medicion_id=m.id AND uv.sensor_key='uv_raw'
INNER JOIN lecturas t ON t.medicion_id=m.id AND t.sensor_key='temperatura_c'
WHERE m.origen='referencia'
ORDER BY uv.valor DESC LIMIT 25;
```

Dentro de Administración puedes filtrar por fecha, hora y origen, explorar las tablas y descargar CSV.

## 2. Lecturas reales desde Arduino cada 30 segundos

### Montaje físico

| Sensor / pantalla | Arduino UNO | Alimentación |
|---|---|---|
| AM2302/DHT22 DAT | D2 | VCC 5 V, GND |
| Sensor de gas tipo MQ AO | A0 | VCC 5 V, GND (si coincide especificación) |
| Sensor UV morado SIG | A1 | VCC según placa, GND; verificar voltaje admitido |
| LCD I²C SDA | A4 | VCC 5 V, GND |
| LCD I²C SCL | A5 | Dirección detectada `0x3F` |

La placa UNO alimenta por USB, y todos los GND comparten tierra.

1. En Arduino IDE 1.8.x instala `LiquidCrystal I2C` y `DHT sensor library` de Adafruit (con la dependencia `Adafruit Unified Sensor`).
2. Carga el archivo `arduino/estacion_yachay/estacion_yachay.ino`.
3. Abre el Monitor Serie a **9600 baudios** para comprobar una línea JSON cada 30 s. La LCD cambia de pantalla cada 3 s.
4. **Cierra el Monitor Serie** para liberar el puerto COM.
5. Con la app de Streamlit abierta en una terminal, abre una **segunda terminal** y ejecuta:

```powershell
.venv\Scripts\python.exe captura_serial.py --puerto COM4 --baudios 9600
```

Usa el puerto COM que corresponda a tu Arduino, no necesariamente COM4. En Linux puede ser `/dev/ttyACM0`.

Python guarda los datos de Arduino en:
- `data/lecturas_arduino.csv`
- `data/lecturas_arduino.jsonl`
- `data/estacion_yachay.db` (origen `arduino`)

Se conserva el historial regional. **Sólo el capturador registra muestras físicas**. La portada prioriza las mediciones del Arduino si la última muestra tiene menos de dos minutos; si no, vuelve a mostrar el historial con su etiqueta correspondiente.

### Ejemplo de línea recibida por USB

```json
{"temperatura_c":22.90,"humedad_pct":66.10,"uv_raw":332,"gas_raw":248}
```

Un Arduino UNO normal no tiene reloj de tiempo real: la computadora agrega cada fecha/hora de Ecuador y redondea al bloque de 30 segundos (00 o 30).

## 3. Predicción y recomendaciones

- La **regresión lineal** incorpora hora del día (senos y cosenos) y tendencia temporal. Entrena con datos agregados a una hora y pronostica las siguientes 24 h. Su evaluación deja el último día como validación, **sin mezclar datos futuros**.
- Un modelo sencillo de persistencia (mismo horario del día anterior) sirve de comparación. No asumir que la red o regresión es superior si su MAE es más alto.
- La **MLPClassifier** usa temperatura, humedad, índice UV *de referencia* y gas ADC *de referencia*, con clases generadas por reglas explícitas. Genera acciones de protección solar, hidratación y comprobación del ambiente; las reglas protectoras mínimas tienen prioridad si la red falla.
- Recomendación de mascarilla: el módulo MQ no es medidor PM2.5 ni CO₂ certificado. La app **no** ordena usar mascarilla por un supuesto AQI inexistente; en cambio recomienda verificar fuentes oficiales y reducir exposición si hay humo real.

## 4. Alarma y reloj

- El reloj usa JavaScript local con zona horaria `America/Guayaquil` y se actualiza **cada segundo**, sin volver a consultar SQLite cada segundo.
- La sección pública se actualiza **cada 30 s**, siempre que se mantenga abierta la aplicación, y busca registros recientes.
- Con fuente `arduino`, el aviso UV se activa si `uv_raw >= YACHAY_UV_RAW_UMBRAL` (valor predeterminado **550 cuentas ADC**), un umbral **experimental ajustable**. **No** es umbral médico de UVI.
- En historial de referencia, avisa ante `uv_indice_referencia >= 6`, **etiquetado como reconstruido**.
- El aviso visual funciona sin permisos; los navegadores suelen bloquear sonidos automáticos. El botón de alerta permite **habilitar/probar** sonido y solicitar permiso de notificaciones.

## 5. Contraseña y seguridad

- Acceso local solicitado: `Alexander9`.
- El dashboard privado no se ejecuta ni muestra contenido a visitantes sin sesión válida.
- Puedes cambiar la clave a través de `.streamlit/secrets.toml`, copiando el archivo `secrets.toml.example`:
  ```toml
  ADMIN_PASSWORD = "USA_UNA_CLAVE_LARGA_Y_UNICA"
  ```
- También puedes iniciar con variable de entorno en PowerShell:
  ```powershell
  $env:YACHAY_ADMIN_PASSWORD="CLAVE_PRIVADA_AQUI"
  .venv\Scripts\python.exe -m streamlit run app.py
  ```
- **No publiques una app a Internet con la contraseña de demostración**; usa autenticación individual/OIDC, HTTPS y restricciones de red para seguridad real.

## 6. Actualizar desde un proveedor meteorológico

Cuando Open-Meteo tenga la serie archivada del 19–25 de noviembre (hay retrasos de publicación), con conexión a Internet ejecuta:

```powershell
.venv\Scripts\python.exe actualizar_referencia_openmeteo.py
```

El script obtiene anclajes horarios de temperatura, humedad, presión y radiación de onda corta; interpola a los intervalos de 30 s para conservar el mismo formato y actualiza el CSV y SQLite. **Tampoco son lecturas físicas a 30 s**. Si la API no está disponible, el CSV incluido se conserva y Streamlit seguirá funcionando.

## 7. Solución rápida de errores

- `streamlit no existe`: instala dependencias con el Python de `.venv` y lanza con `python -m streamlit run app.py`.
- `No hay COM4`: mira Herramientas → Puerto en Arduino IDE y usa el COM correcto.
- `PermissionError puerto ocupado`: cierra el Monitor Serie y cualquier programa que esté usando el puerto.
- `DHT.h: No such file`: instala la biblioteca DHT Sensor Library por Adafruit y dependencia Unified Sensor.
- LCD iluminada sin texto: comprueba dirección `0x3F`, potenciómetro del contraste, GND, VCC, SDA A4 y SCL A5.
- El histórico parece antiguo: correcto; el reloj es actual, pero los datos del CSV son del periodo especificado. Conecta el Arduino + Python para empezar a recoger datos nuevos.
- `Sin calibración UV`: el sistema muestra ADC e informa del riesgo de forma **experimental**; no presentarlo como UVI físico.

**Fuentes técnicas:** [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) · [OMS UV](https://www.who.int/news-room/questions-and-answers/item/radiation-the-ultraviolet-%28UV%29-INDEX) · [Streamlit](https://docs.streamlit.io) · [Geografía Urcuquí](https://www.geodatos.net/coordenadas/ecuador/urcuqui).
