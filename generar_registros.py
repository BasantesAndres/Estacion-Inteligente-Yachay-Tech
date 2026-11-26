"""Construye una serie de referencia meteorológica cada 30 segundos.

PROCEDENCIA: reconstrucción educativa con máximos/mínimos diarios publicados
por AccuWeather (consulta del calendario Urcuquí noviembre 2026) y perfiles
modelados. NO son mediciones realizadas por el Arduino ni observaciones de
estación a intervalos de 30 s. La columna 'origen' conserva esa diferencia.

Véase FUENTES.md; cuando hay registros físicos, captura_serial.py escribe
un origen independiente y nunca altera el historial de referencia.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
CSV = ROOT/'data'/'registros_meteorologicos_urcuqui.csv'
START = pd.Timestamp('2026-11-19 15:40:00')
END = pd.Timestamp('2026-11-25 23:59:30')
# Convertidos de °F a °C, redondeados a décimas. Valores del calendario
# comercial publicado, no lecturas instrumentales verificadas del campus.
DAILY = {
 '2026-11-19': (16.1,22.2,.83),
 '2026-11-20': (11.7,20.6,.88),
 '2026-11-21': (11.1,20.6,.73),
 '2026-11-22': (11.7,21.1,.90),
 '2026-11-23': (11.1,20.6,.74),
 '2026-11-24': (11.7,21.1,.80),
 '2026-11-25': (11.7,21.1,.85),
}

def create_records(path: Path = CSV, seed:int=20261119) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    times = pd.date_range(START, END, freq='30s')
    n=len(times)
    dates = times.strftime('%Y-%m-%d')
    seconds = times.hour*3600+times.minute*60+times.second
    hour = np.asarray(seconds)/3600
    indices = np.array([(pd.Timestamp(d)-pd.Timestamp('2026-11-19')).days for d in dates])
    tmin=np.array([DAILY[d][0] for d in dates]); tmax=np.array([DAILY[d][1] for d in dates])
    clarity=np.array([DAILY[d][2] for d in dates])
    # Perfil diario suave: mínimas en la madrugada y máximas hacia 14 h.
    phase=(hour-5.3)/24*2*np.pi
    heating=(1-np.cos(phase))/2
    heating=heating**1.17
    # Ruido autocorrelacionado: pequeñas oscilaciones sin saltos aleatorios fuertes.
    slow_noise=rng.normal(0,.045,n)
    fast=np.convolve(rng.normal(0,.07,n),np.ones(21)/21,mode='same')
    temperature=np.clip(tmin+(tmax-tmin)*heating+fast+slow_noise,tmin-.25,tmax+.25)
    humidity=86-3.8*(temperature-16)+4*np.sin(2*np.pi*indices/6)+np.convolve(rng.normal(0,2.5,n),np.ones(31)/31,mode='same')
    humidity=np.clip(humidity,43,97)
    # Aproximación de sol local; la UV es estrictamente cero en noche.
    dawn=5+55/60+indices/360; dusk=18+2/60+indices/360
    daylight=(hour>=dawn)&(hour<=dusk)
    progress=np.clip((hour-dawn)/(dusk-dawn),0,1)
    solar_shape=np.sin(np.pi*progress)**1.45
    # Atenuación lenta atribuible a nubosidad, sin presentar nubes observadas.
    minutecloud=np.convolve(rng.normal(0,.38,n),np.ones(241)/241,mode='same')
    uv_index=np.where(daylight,np.clip(12.0*solar_shape*clarity*(1+minutecloud),0,12.5),0)
    # SIG analógico UV estimado para probar la aplicación; no es conversión
    # validada ni calibración del módulo UV presente en el prototipo.
    uv_raw=np.where(daylight,np.clip(np.round(uv_index*59+rng.normal(0,2.5,n)),0,1023),0).astype(int)
    # Salida aproximada de sensor MQ, no equivale a CO2 ppm ni PM2.5.
    morning=np.exp(-.5*((hour-7.5)/1.7)**2)
    evening=np.exp(-.5*((hour-18.0)/1.9)**2)
    gas=225+58*morning+71*evening+10*np.sin(indices*1.9)+rng.normal(0,6.0,n)
    gas=np.clip(np.rint(gas),0,1023).astype(int)
    # Presión meramente referencial (NO instrumento conectado).
    pressure=780.4+1.8*np.cos(2*np.pi*(hour-9)/24)+.55*np.cos(2*np.pi*indices/5)+rng.normal(0,.12,n)
    df=pd.DataFrame({
      'station_id':'YACHAY_URCUQUI_01',
      'timestamp_local':times.strftime('%Y-%m-%d %H:%M:%S'),
      'origen':'referencia',
      'procedencia':'reconstruccion_meteorologica_regional',
      'calidad':'estimada_no_instrumental',
      'temperatura_c':np.round(temperature,2),
      'humedad_pct':np.round(humidity,2),
      'uv_raw':uv_raw,
      'uv_indice_referencia':np.round(uv_index,2),
      'gas_raw':gas,
      'presion_hpa_referencia':np.round(pressure,2),
    })
    assert len(df)==18280
    assert (df.loc[~daylight,'uv_raw']==0).all()
    assert (df.loc[~daylight,'uv_indice_referencia']==0).all()
    assert not df.timestamp_local.duplicated().any()
    path.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(path,index=False,encoding='utf-8-sig',float_format='%.2f')
    return df

if __name__=='__main__':
    data=create_records();print(f'{len(data):,} registros → {CSV}')
    print(data[['timestamp_local','temperatura_c','humedad_pct','uv_raw','gas_raw']].head(4).to_string(index=False))
