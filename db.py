"""SQLite relacional para estación Yachay Tech: referencias y capturas genuinas."""
from __future__ import annotations
import csv, sqlite3, math
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DB_PATH=ROOT/'data'/'estacion_yachay.db'
CSV_PATH=ROOT/'data'/'registros_meteorologicos_urcuqui.csv'
STATION='YACHAY_URCUQUI_01'
MEASURES={
 'temperatura_c':('Temperatura','°C'),
 'humedad_pct':('Humedad','%'),
 'uv_raw':('UV (señal del ADC)','cuentas 0–1023'),
 'uv_indice_referencia':('Índice UV de referencia','UVI estimado'),
 'gas_raw':('Gas (señal del ADC)','cuentas 0–1023'),
 'presion_hpa_referencia':('Presión de referencia','hPa estimados'),
}
META=['station_id','timestamp_local','origen','procedencia','calidad']
COLUMNS=META+list(MEASURES)
SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS estaciones (
 station_id TEXT PRIMARY KEY, nombre TEXT NOT NULL, ubicacion TEXT NOT NULL, timezone TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sensores (
 sensor_key TEXT PRIMARY KEY, nombre TEXT NOT NULL, unidad TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mediciones (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 station_id TEXT NOT NULL REFERENCES estaciones(station_id),
 timestamp_local TEXT NOT NULL,
 origen TEXT NOT NULL CHECK(origen IN ('referencia','arduino')),
 procedencia TEXT NOT NULL,
 calidad TEXT NOT NULL,
 UNIQUE(station_id,timestamp_local,origen));
CREATE TABLE IF NOT EXISTS lecturas (
 medicion_id INTEGER NOT NULL REFERENCES mediciones(id) ON DELETE CASCADE,
 sensor_key TEXT NOT NULL REFERENCES sensores(sensor_key),
 valor REAL NOT NULL,
 PRIMARY KEY(medicion_id,sensor_key));
CREATE INDEX IF NOT EXISTS idx_mediciones_fecha ON mediciones(timestamp_local);
CREATE INDEX IF NOT EXISTS idx_mediciones_origen ON mediciones(origen,timestamp_local);
CREATE INDEX IF NOT EXISTS idx_lecturas_sensor ON lecturas(sensor_key, valor);
'''

def connect(path=DB_PATH,readonly=False):
    p=Path(path)
    if readonly:
        con=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True,timeout=15)
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        con=sqlite3.connect(str(p),timeout=15)
        con.execute('PRAGMA journal_mode=WAL;')
    con.execute('PRAGMA foreign_keys=ON;')
    con.row_factory=sqlite3.Row
    return con

def init_db(path=DB_PATH):
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.execute('INSERT OR IGNORE INTO estaciones VALUES(?,?,?,?)',
            (STATION,'Estación ambiental · Yachay Tech','Campus Yachay Tech, Urcuquí, Ecuador','America/Guayaquil'))
        conn.executemany('INSERT OR IGNORE INTO sensores VALUES(?,?,?)',[(k,*v) for k,v in MEASURES.items()])
        conn.commit()

def normalized(raw):
    item={k:raw.get(k) for k in COLUMNS}
    item['station_id']=str(item['station_id'] or STATION)
    item['timestamp_local']=str(item['timestamp_local'])
    datetime.strptime(item['timestamp_local'],'%Y-%m-%d %H:%M:%S')
    if item['origen'] not in {'referencia','arduino'}:
        raise ValueError('origen inválido')
    item['procedencia']=str(item.get('procedencia') or ('arduino_usb_serial' if item['origen']=='arduino' else 'reconstruccion_meteorologica_regional'))
    item['calidad']=str(item.get('calidad') or ('sin_calibrar' if item['origen']=='arduino' else 'estimada_no_instrumental'))
    for m in MEASURES:
        v=item.get(m)
        if v is None or str(v).strip().lower() in {'','none','nan','null'}:
            item[m]=None
            continue
        v=float(v)
        if not math.isfinite(v):raise ValueError('No finito: '+m)
        item[m]=v
    for key,low,high in [('temperatura_c',-30,65),('humedad_pct',0,100),('uv_raw',0,1023),('gas_raw',0,1023),('uv_indice_referencia',0,25),('presion_hpa_referencia',500,1100)]:
        if item[key] is not None and not low<=item[key]<=high:
            raise ValueError('fuera de rango '+key)
    return item

def add_row(con, raw):
    r=normalized(raw)
    con.execute('''INSERT INTO mediciones(station_id,timestamp_local,origen,procedencia,calidad)
      VALUES(?,?,?,?,?) ON CONFLICT(station_id,timestamp_local,origen)
      DO UPDATE SET procedencia=excluded.procedencia,calidad=excluded.calidad''',
      tuple(r[k] for k in META))
    mid=con.execute('SELECT id FROM mediciones WHERE station_id=? AND timestamp_local=? AND origen=?',
        (r['station_id'],r['timestamp_local'],r['origen'])).fetchone()[0]
    con.executemany('''INSERT INTO lecturas (medicion_id,sensor_key,valor) VALUES(?,?,?)
         ON CONFLICT(medicion_id,sensor_key) DO UPDATE SET valor=excluded.valor''',
         [(mid,k,r[k]) for k in MEASURES if r[k] is not None])
    return r

def import_csv(csvpath=CSV_PATH,path=DB_PATH):
    init_db(path)
    n=0
    with open(csvpath,'r',encoding='utf-8-sig',newline='') as f,connect(path) as con:
        reader=csv.DictReader(f)
        if not set(COLUMNS).issubset(reader.fieldnames or []):
            raise ValueError('CSV con columnas faltantes')
        for row in reader:
            add_row(con,row);n+=1
            if n%1000==0:con.commit()
        con.commit()
    return n

def get_data(path=DB_PATH,origen=None,start=None,end=None):
    import pandas as pd
    where=[];args=[]
    if origen is not None:where.append('m.origen=?');args.append(origen)
    if start:where.append('m.timestamp_local>=?');args.append(str(start))
    if end:where.append('m.timestamp_local<=?');args.append(str(end))
    clause=(' WHERE '+' AND '.join(where)) if where else ''
    pivots=',\n'.join("MAX(CASE WHEN l.sensor_key='%s' THEN l.valor END) AS %s"%(k,k) for k in MEASURES)
    sql=f'''SELECT m.id,m.station_id,m.timestamp_local,m.origen,m.procedencia,m.calidad,{pivots}
       FROM mediciones m LEFT JOIN lecturas l ON l.medicion_id=m.id
       {clause} GROUP BY m.id ORDER BY m.timestamp_local ASC'''
    with connect(path,readonly=True) as con: df=pd.read_sql_query(sql,con,params=args)
    if not df.empty:
        df.timestamp_local=pd.to_datetime(df.timestamp_local)
        df['fecha']=df.timestamp_local.dt.date
        df['hora']=df.timestamp_local.dt.strftime('%H:%M:%S')
    return df

def sql_readonly(query: str,path=DB_PATH):
    import pandas as pd
    q=query.strip().rstrip(';').strip()
    # Solo lectura: el modo ro, query_only y prohibición de instrucciones múltiples
    # protegen incluso si un SELECT lleva CTE o funciones SQL no previstas.
    if not q.lower().startswith(('select ','with ')) or ';' in q:
        raise ValueError('Sólo se permiten consultas SELECT o WITH de lectura.')
    with connect(path,readonly=True) as con:
        con.execute('PRAGMA query_only=ON;')
        con.set_progress_handler(lambda: 1 if False else 0,10000)
        return pd.read_sql_query(q,con)

if __name__=='__main__':
    n=import_csv();print('Registros importados:',n)
