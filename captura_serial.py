"""Captura genuina cada 30s. Arduino envía JSON (Serial 9600).

IMPORTANTE: cerrar el Monitor Serie antes de abrir el puerto en Python.
Los valores uv_raw y gas_raw son señales ADC 0-1023 NO calibradas.
"""
from __future__ import annotations
import argparse,csv,json,time
from datetime import datetime,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from db import ROOT,DB_PATH,COLUMNS,STATION,connect,init_db,add_row

TZ=ZoneInfo('America/Guayaquil')

def bucket(now=None):
    ts=(now or datetime.now(TZ)).replace(microsecond=0)
    return ts.replace(second=(ts.second//30)*30)

def from_payload(payload,at=None):
    if not isinstance(payload,dict):raise ValueError('Mensaje JSON no es objeto')
    if not {'temperatura_c','humedad_pct','uv_raw','gas_raw'}.intersection(payload):
        raise ValueError('Mensaje sin lecturas conocidas')
    return dict(station_id=STATION,timestamp_local=bucket(at).strftime('%Y-%m-%d %H:%M:%S'),
        origen='arduino',procedencia='arduino_uno_usb',calidad='no_calibrado',
        temperatura_c=payload.get('temperatura_c'),humedad_pct=payload.get('humedad_pct'),
        uv_raw=payload.get('uv_raw'),uv_indice_referencia=None,gas_raw=payload.get('gas_raw'),
        presion_hpa_referencia=None)

def capture(port,baud,db):
    import serial  # Sólo requerido al capturar del puerto físico
    init_db(db)
    csvp=ROOT/'data'/'lecturas_arduino.csv'
    jsonp=ROOT/'data'/'lecturas_arduino.jsonl'
    first=not csvp.exists() or csvp.stat().st_size==0
    print('Conectando a',port,'a',baud,'baudios; intervalo esperado 30 s...')
    with serial.Serial(port,baudrate=baud,timeout=10) as arduino,connect(db) as con, \
        csvp.open('a',encoding='utf-8-sig',newline='') as csvf,jsonp.open('a',encoding='utf-8') as jsonf:
        writer=csv.DictWriter(csvf,fieldnames=COLUMNS)
        if first:writer.writeheader()
        last_bucket=None
        while True:
            raw=arduino.readline().decode('utf-8',errors='replace').strip()
            if not raw or not raw.startswith('{'):continue
            try:
                packet=json.loads(raw)
                row=from_payload(packet)
                if row['timestamp_local']==last_bucket:
                    # Evita doble línea CSV si Arduino emitió dos muestras en un mismo periodo.
                    continue
                validated=add_row(con,row)
                con.commit()
                writer.writerow(validated);csvf.flush()
                jsonf.write(json.dumps(validated,ensure_ascii=False)+'\n');jsonf.flush()
                last_bucket=row['timestamp_local']
                print(last_bucket,' T:',validated['temperatura_c'], ' H:',validated['humedad_pct'],
                      ' UV ADC:',validated['uv_raw'],' GAS ADC:',validated['gas_raw'])
            except (ValueError,TypeError,json.JSONDecodeError) as e:
                print('Mensaje descartado:',raw[:120],'-',str(e))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--puerto',required=True,help='Ejemplo: COM4')
    p.add_argument('--baudios',type=int,default=9600)
    p.add_argument('--db',type=Path,default=DB_PATH)
    opt=p.parse_args()
    try:capture(opt.puerto,opt.baudios,opt.db)
    except KeyboardInterrupt:print('Captura detenida. Lecturas guardadas.')
