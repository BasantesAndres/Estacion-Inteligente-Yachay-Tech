"""Actualiza la base meteorológica usando datos HORARIOS de Open-Meteo.

No puede transformar estimaciones horarias en mediciones físicas de 30 s.
La interpolación queda etiquetada como fuente meteorológica interpolada.
Archivos locales actuales permanecen intactos si la API no responde.
Ejecutar tras el retraso de publicación de los datos ERA5 (varios días).
"""
from __future__ import annotations
import json,urllib.parse,urllib.request
from pathlib import Path
import numpy as np
import pandas as pd
from generar_registros import START,END,CSV,create_records
from db import import_csv

API='https://archive-api.open-meteo.com/v1/archive'
LAT=0.41845
LON=-78.19477
VARS='temperature_2m,relative_humidity_2m,surface_pressure,shortwave_radiation'

def download_hourly():
    q=urllib.parse.urlencode({'latitude':LAT,'longitude':LON,'start_date':'2026-11-19',
        'end_date':'2026-11-25','hourly':VARS,'timezone':'America/Guayaquil'})
    url=API+'?'+q
    with urllib.request.urlopen(url,timeout=35) as res:
        data=json.loads(res.read().decode('utf-8'))
    if 'hourly' not in data:
        raise RuntimeError('La API aún no ofrece estas fechas: '+str(data)[:300])
    h=pd.DataFrame(data['hourly']);h['time']=pd.to_datetime(h['time'])
    h=h.set_index('time').sort_index()
    for x in ('temperature_2m','relative_humidity_2m','surface_pressure','shortwave_radiation'):
        if x not in h.columns or h[x].isna().sum()>3:
            raise RuntimeError('Datos históricos incompletos: '+x)
    return h,url

def update():
    h,url=download_hourly()
    # El esqueleto contiene perfiles electrónicos ilustrativos (ADC)
    # para los sensores que NO cubre Open-Meteo.
    base=create_records(CSV)
    axis=pd.DatetimeIndex(base.timestamp_local)
    model=h.reindex(h.index.union(axis)).sort_index().interpolate(method='time').reindex(axis).ffill().bfill()
    rg=np.random.default_rng(20261125)
    base['temperatura_c']=(model.temperature_2m.to_numpy()+rg.normal(0,.035,len(base))).round(2)
    base['humedad_pct']=np.clip(model.relative_humidity_2m.to_numpy()+rg.normal(0,.19,len(base)),0,100).round(2)
    base['presion_hpa_referencia']=model.surface_pressure.to_numpy().round(2)
    # UV estimado por radiación de onda corta; no es UVI calibrado.
    hour=axis.hour.to_numpy()+axis.minute.to_numpy()/60
    daytime=(hour>=5.9)&(hour<=18.1)
    uv=np.where(daytime,np.clip(model.shortwave_radiation.to_numpy()*0.0132,0,13),0)
    base['uv_indice_referencia']=np.round(uv,2)
    base['uv_raw']=np.where(daytime,np.clip(np.round(uv*59+rg.normal(0,2,len(base))),0,1023),0).astype(int)
    base['procedencia']='open_meteo_horario_interpolado_con_adc_reconstruido'
    base['calidad']='meteorologia_modelada_interpolada'
    base.to_csv(CSV,index=False,encoding='utf-8-sig',float_format='%.2f')
    print('Fuente consultada:',url)
    print('Filas meteorológicas actualizadas:',len(base))
    print('SQLite registros actualizados:',import_csv())

if __name__=='__main__':
    try:update()
    except Exception as e:
        print('No se pudo obtener el histórico. El CSV incluido sigue siendo utilizable.')
        print(type(e).__name__,str(e))
        raise SystemExit(1)
