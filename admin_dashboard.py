"""Sólo importar desde app.py tras autenticación en sesión."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from db import DB_PATH, CSV_PATH, connect, get_data, sql_readonly, import_csv
from modelos import hourly_forecast, neural_forecast

SQL_EXAMPLES={
 'UV más alto + temperatura (INNER JOIN)':'''SELECT m.timestamp_local AS fecha_hora,
       uv.valor AS uv_adc, t.valor AS temperatura_c, h.valor AS humedad_pct
FROM mediciones m
INNER JOIN lecturas uv ON uv.medicion_id=m.id AND uv.sensor_key='uv_raw'
INNER JOIN lecturas t ON t.medicion_id=m.id AND t.sensor_key='temperatura_c'
INNER JOIN lecturas h ON h.medicion_id=m.id AND h.sensor_key='humedad_pct'
WHERE m.origen='referencia'
ORDER BY uv.valor DESC LIMIT 25''',
 'Valor máximo de gas por día':'''SELECT substr(m.timestamp_local,1,10) AS fecha,
  MAX(g.valor) AS gas_adc_maximo, ROUND(AVG(g.valor),1) AS gas_adc_promedio
FROM mediciones m
INNER JOIN lecturas g ON g.medicion_id=m.id AND g.sensor_key='gas_raw'
GROUP BY substr(m.timestamp_local,1,10) ORDER BY fecha''',
 'Temperatura y humedad por hora':'''SELECT substr(m.timestamp_local,1,13) AS hora,
 ROUND(AVG(t.valor),2) AS temperatura_c,
 ROUND(AVG(h.valor),2) AS humedad_pct
FROM mediciones m
INNER JOIN lecturas t ON t.medicion_id=m.id AND t.sensor_key='temperatura_c'
INNER JOIN lecturas h ON h.medicion_id=m.id AND h.sensor_key='humedad_pct'
GROUP BY substr(m.timestamp_local,1,13) ORDER BY hora DESC LIMIT 168''',
 'Conteo de registros por origen':'''SELECT origen,procedencia,COUNT(*) AS registros,
 MIN(timestamp_local) AS primero,MAX(timestamp_local) AS ultimo
FROM mediciones GROUP BY origen,procedencia''',
}

def show_admin():
    if not st.session_state.get('authenticated',False):
        st.error('Acceso denegado.');return
    if not DB_PATH.exists():
        st.error('No se encontró la base SQLite. Ejecuta python importar_csv.py');return
    df=get_data(DB_PATH)
    if df.empty:st.info('Sin lecturas.');return
    tabs=st.tabs(['📊 Monitor','🗃️ Datos y filtros','🧮 Consultas SQL','🧠 Modelos','🔌 IoT y configuración'])
    with tabs[0]:monitor(df)
    with tabs[1]:explore(df)
    with tabs[2]:sql_lab()
    with tabs[3]:models_tab(df)
    with tabs[4]:hardware_tab(df)

def monitor(df):
    st.subheader('Supervisión del sistema')
    ref=df[df.origen=='referencia'];ard=df[df.origen=='arduino']
    cols=st.columns(4)
    vals=[('Registros totales',f'{len(df):,}'),('Historial regional',f'{len(ref):,}'),
          ('Lecturas Arduino',str(len(ard))),('Intervalo esperado','30 s')]
    for c,(label,value) in zip(cols,vals):
        with c:st.metric(label,value)
    st.caption('Los datos de referencia son reconstruidos; sólo las filas `arduino` corresponden al montaje físico.')
    if not ard.empty:
        last=ard.iloc[-1]
        age=(datetime.now()-last.timestamp_local.to_pydatetime()).total_seconds()
        st.info(f'Última captura Arduino: {last.timestamp_local:%d/%m/%Y %H:%M:%S} · antigüedad aproximada {age:.0f} s')
    else:st.info('Todavía no se ha recibido ninguna medición desde el Arduino. El historial está disponible para explorar.')
    d=df.set_index('timestamp_local').sort_index()
    source=st.radio('Origen a visualizar',['referencia','arduino'],horizontal=True)
    view=d[d.origen==source]
    if view.empty:st.info('No hay lecturas de este origen');return
    # Se agregan 30 segundos a media de 15 minutos para evitar saturación gráfica.
    h=view[['temperatura_c','humedad_pct','uv_raw','gas_raw']].resample('15min').mean()
    a,b=st.columns(2)
    with a:st.line_chart(h[['temperatura_c']],height=250)
    with b:st.line_chart(h[['humedad_pct']],height=250)
    c,d2=st.columns(2)
    with c:st.line_chart(h[['uv_raw']],height=235)
    with d2:st.line_chart(h[['gas_raw']],height=235)
    st.caption('UV y gas son cuentas ADC, NO índice UV certificado, CO₂ ppm ni AQI.')

def explore(df):
    st.subheader('Explorar registros por fecha, hora y fuente')
    c1,c2,c3=st.columns(3)
    with c1:src=st.selectbox('Origen',['Todos','referencia','arduino'])
    selected=df if src=='Todos' else df[df.origen==src]
    if selected.empty:st.info('Origen sin datos');return
    d0=selected.timestamp_local.min().date();d1=selected.timestamp_local.max().date()
    with c2:begin=st.date_input('Fecha inicial',d0,min_value=d0,max_value=d1)
    with c3:end=st.date_input('Fecha final',d1,min_value=d0,max_value=d1)
    if begin>end:st.error('La fecha inicial debe ser anterior o igual a la final');return
    filtered=selected[(selected.timestamp_local.dt.date>=begin)&(selected.timestamp_local.dt.date<=end)]
    hours=st.slider('Rango de horas',0,23,(0,23))
    filtered=filtered[filtered.timestamp_local.dt.hour.between(*hours)]
    st.caption(f'{len(filtered):,} registros filtrados.')
    st.dataframe(filtered.drop(columns=['id','fecha','hora'],errors='ignore'),
                 use_container_width=True,height=385,hide_index=True)
    st.download_button('⬇ Descargar selección CSV',data=filtered.to_csv(index=False).encode('utf-8-sig'),
                       file_name='registros_filtrados_urcuqui.csv',mime='text/csv')
    if len(filtered)>6:
        cols=['temperatura_c','humedad_pct','uv_raw','gas_raw']
        corr=filtered[cols].corr()
        fig=px.imshow(corr,text_auto='.2f',color_continuous_scale='RdBu_r',zmin=-1,zmax=1)
        fig.update_layout(height=390,paper_bgcolor='rgba(0,0,0,0)',font={'color':'white'})
        st.plotly_chart(fig,use_container_width=True)

def sql_lab():
    st.subheader('Laboratorio SQL · INNER JOIN')
    name=st.selectbox('Consulta preparada',list(SQL_EXAMPLES))
    if st.session_state.get('sql_example_selected')!=name:
        st.session_state['sql_text']=SQL_EXAMPLES[name]
        st.session_state['sql_example_selected']=name
    query=st.text_area('Editor SQL sólo lectura',key='sql_text',height=220)
    if st.button('Ejecutar SELECT',type='primary'):
        try:
            out=sql_readonly(query)
            st.success(f'Consulta correcta: {len(out)} filas.')
            st.dataframe(out,use_container_width=True,hide_index=True)
            st.download_button('Exportar resultado',out.to_csv(index=False).encode('utf-8-sig'),
                               'resultado_sql.csv',mime='text/csv')
        except Exception as ex:st.error('Consulta no válida: '+str(ex))
    st.caption('La base usa tablas relacionadas: estaciones → mediciones → lecturas ← sensores. El editor está limitado a consultas de lectura.')

def models_tab(df):
    st.subheader('Validación del modelo predictivo')
    data=df[df.origen=='referencia']
    try:forecast,metrics=hourly_forecast(data)
    except Exception as ex:st.error(str(ex));return
    st.markdown('La regresión lineal utiliza patrones horarios y tendencia. No se mezclan muestras del futuro para evaluar el pasado.')
    st.dataframe(metrics,use_container_width=True,hide_index=True)
    st.caption('MAE: error absoluto medio; se compara con repetir la hora del día anterior. Cuatro o siete días son insuficientes para predicciones operativas fiables.')
    st.subheader('Regresión lineal · 24 horas siguientes')
    st.dataframe(forecast,use_container_width=True,hide_index=True)
    st.download_button('Descargar pronóstico',forecast.to_csv(index=False).encode('utf-8-sig'),
                       'pronostico_regresion.csv',mime='text/csv')
    st.markdown('#### Predicción neuronal adicional (MLPRegressor)')
    with st.spinner('Entrenando la red numérica de comparación...'):
        neural,err=neural_forecast(data)
    st.dataframe(err,use_container_width=True,hide_index=True)
    compare=forecast[['fecha_hora','temperatura_c']].rename(columns={'temperatura_c':'Regresión lineal'}).merge(
        neural[['fecha_hora','temperatura_c']].rename(columns={'temperatura_c':'MLPRegressor'}),on='fecha_hora')
    st.line_chart(compare.set_index('fecha_hora'),height=260)
    st.markdown('**Red neuronal de recomendaciones:** `MLPClassifier`, con dos capas ocultas de 24 y 16 neuronas. Se entrena con etiquetas basadas en reglas preventivas explícitas; no sustituye a indicadores oficiales ni a la calibración UV.')

def hardware_tab(df):
    st.subheader('Integración con Arduino UNO')
    st.markdown('''**Conexiones del montaje confirmado**

| Elemento | Pin Arduino |
|---|---|
| AM2302 / DHT22 DAT | D2 |
| Sensor MQ AO | A0 |
| Sensor UV SIG | A1 |
| LCD I²C SDA y SCL | A4 y A5 |
| LCD I²C dirección | `0x3F` |

Los tres sensores comparten GND. La LCD y el DHT22 admiten 5 V en el montaje descrito. Comprueba la tensión admitida por el módulo UV antes de alimentarlo. 
''')
    st.code('python captura_serial.py --puerto COM4 --baudios 9600',language='powershell')
    st.info('El Monitor Serie de Arduino IDE y Python no pueden mantener abierto COM4 simultáneamente.')
    st.markdown('**Formato JSON real del programa Arduino:**')
    st.code('{"temperatura_c":22.90,"humedad_pct":66.10,"uv_raw":332,"gas_raw":248}',language='json')
    st.caption('El código de Arduino envía una muestra cada 30 segundos; Python añade fecha/hora y escribe en SQLite, CSV y JSONL.')
    threshold=st.slider('Alarma UV — umbral instrumental (ADC)',0,1023,int(os.getenv('YACHAY_UV_RAW_UMBRAL',550)),25)
    st.code(f'$env:YACHAY_UV_RAW_UMBRAL="{threshold}"\npython -m streamlit run app.py',language='powershell')
    st.warning('Este umbral por señal cruda es una alerta experimental; antes de afirmar que la radiación es perjudicial según UVI, hay que calibrar el sensor contra una referencia.')
    if st.button('Reimportar historial desde CSV (conservar Arduino)'):
        try:
            n=import_csv(CSV_PATH,DB_PATH)
            st.success(f'{n} filas del historial actualizadas. Se conservaron las capturas físicas existentes.')
        except Exception as exc:st.error(str(exc))
    with st.expander('Procedencia y limitaciones'):
        st.markdown('''- **referencia:** reconstrucción a intervalos de 30 s con máximos/mínimos regionales publicados y perfiles matemáticos; no observación de sensores.
- **arduino:** lectura física capturada por USB/serial desde la estación.
- **UV/gas ADC:** señales sin calibración. No expresan UVI, µg/m³ ni CO₂ ppm.
- **Presión de referencia:** perfil geográfico ilustrativo; no existe BME280 instalado.
- **Recomendaciones neuronales:** aprendizaje de reglas preventivas, no asesoría clínica.''')
