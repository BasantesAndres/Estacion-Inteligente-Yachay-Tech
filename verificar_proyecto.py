"""Pruebas básicas de integridad del proyecto, sin Streamlit ni hardware."""
from datetime import datetime,timedelta
import sqlite3
import pandas as pd
from db import DB_PATH,CSV_PATH,connect,get_data,sql_readonly
from modelos import hourly_forecast,train_adviser,advise
from captura_serial import from_payload,bucket

def run():
    df=pd.read_csv(CSV_PATH,parse_dates=['timestamp_local'])
    assert len(df)==18280,len(df)
    assert str(df.timestamp_local.min())=='2026-11-19 15:40:00'
    assert str(df.timestamp_local.max())=='2026-11-25 23:59:30'
    assert (df.timestamp_local.diff().dropna().dt.total_seconds()==30).all()
    night=(df.timestamp_local.dt.hour<5)|(df.timestamp_local.dt.hour>=19)
    assert (df.loc[night,'uv_raw']==0).all()
    assert (df.loc[night,'uv_indice_referencia']==0).all()
    assert df.origen.eq('referencia').all()
    assert df['gas_raw'].between(0,1023).all()
    with connect(DB_PATH,readonly=True) as con:
       total=con.execute('SELECT COUNT(*) FROM mediciones WHERE origen=?',('referencia',)).fetchone()[0]
       assert total==18280,total
       join=con.execute('''SELECT COUNT(*) FROM mediciones m
         JOIN lecturas a ON a.medicion_id=m.id AND a.sensor_key='gas_raw'
         JOIN lecturas b ON b.medicion_id=m.id AND b.sensor_key='temperatura_c'
         WHERE m.origen='referencia' ''').fetchone()[0]
       assert join==18280,join
    assert len(sql_readonly('select * from estaciones'))==1
    try:sql_readonly('DELETE FROM mediciones')
    except ValueError:pass
    else:raise AssertionError('Se permitió SQL de escritura.')
    sample=from_payload({'temperatura_c':22.2,'humedad_pct':65.8,'uv_raw':18,'gas_raw':240},datetime(2026,11,25,21,45,58))
    assert sample['timestamp_local']=='2026-11-25 21:45:30'
    assert sample['origen']=='arduino'
    assert sample['uv_indice_referencia'] is None
    fc,mae=hourly_forecast(get_data(DB_PATH,origen='referencia'))
    assert len(fc)==24
    assert str(fc.fecha_hora.min())=='2026-11-26 00:00:00'
    assert str(fc.fecha_hora.max())=='2026-11-26 23:00:00'
    assert (fc[fc.fecha_hora.dt.hour.isin(list(range(5))+list(range(19,24)))]['uv_indice_referencia']==0).all()
    assert not mae.empty
    net=train_adviser()
    ideas=advise(net,26,45,11,620)
    assert len(ideas)>=3
    print('OK: CSV:',len(df),'mediciones; SQLite:',total,'registros; JOIN:',join)
    print('OK: UV nocturna=0, intervalos 30 s, captura Arduino y SQL protegidos')
    print('OK: pronóstico 24 horas + regresión temporal + red neuronal')
    print('Validación\n'+mae.to_string(index=False))
    return fc

if __name__=='__main__':
    f=run()
    f.to_csv('data/pronostico_horario_2026-11-26.csv',index=False,encoding='utf-8-sig')
