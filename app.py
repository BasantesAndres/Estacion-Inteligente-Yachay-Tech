"""Yachay Tech · Portada meteorológica pública + administración privada."""
from __future__ import annotations
import base64, html, hmac, os
from datetime import datetime,timedelta,time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

from db import DB_PATH, get_data
from modelos import hourly_forecast, train_adviser, advise

ROOT=Path(__file__).resolve().parent
TZ=ZoneInfo('America/Guayaquil')
LOGO=ROOT/'assets'/'logo_yachay_tech.png'
WHITE=ROOT/'assets'/'logo_yachay_blanco.png'
st.set_page_config(page_title='Yachay Tech | Monitoreo del Campus',page_icon=Image.open(ROOT/'assets'/'favicon.png'),
                   layout='wide',initial_sidebar_state='collapsed')

CSS='''
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] {font-family:'DM Sans', sans-serif;}
.stApp {background:radial-gradient(ellipse at 20% 5%,#223851 0%,#0c1c2f 46%,#07111d 100%);color:#eef6ff;}
.block-container {max-width:1240px;padding-top:1.45rem;padding-bottom:3rem;}
[data-testid="stHeader"]{background:transparent;}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"]{display:none;}
.stButton > button {background:#1d354f;color:#f4f8ff;border:1px solid #405e7d;border-radius:13px;min-height:41px;font-weight:700;}
.stButton > button:hover {background:#315073;border-color:#8fbce1;color:white;}
[data-testid="stPlotlyChart"]{background:#172c43b0;border:1px solid #45617a66;border-radius:20px;padding:4px 9px;}
.brandrow {display:flex;align-items:center;gap:16px;}
.brandlogo{border-radius:15px;background:#eaf4fd;padding:12px 15px;display:inline-flex;align-items:center;}
.brandlogo img{width:167px;height:auto;}
.brandtitle{font-size:11px;letter-spacing:.16em;font-weight:800;color:#b7cbde;text-transform:uppercase;line-height:1.7;}
.hero{position:relative;overflow:hidden;border:1px solid #90afd155;border-radius:28px;padding:34px 38px;
  background:radial-gradient(circle at 78% 30%,#6a83a14e 0%,transparent 49%),linear-gradient(135deg,#3b597c 0%,#1c3856 55%,#0d253f 100%);
  box-shadow:0 18px 50px #030b186e;}
.hero .location{font-size:11px;letter-spacing:.19em;color:#d5e7f6;font-weight:800;}
.hero h1{font-size:clamp(1.4rem,3.7vw,2.65rem);font-weight:800;letter-spacing:-.05em;margin:10px 0 3px;color:#fff;}
.hero .town{color:#d0e2f2;font-size:14px;}
.hero .degree{font-size:clamp(4.8rem,10vw,7.5rem);font-weight:400;letter-spacing:-.095em;line-height:1.12;margin:7px 0 0;}
.hero .desc{color:#f2f7ff;font-size:16px;font-weight:600;margin:4px 0 9px;}
.hero .hint{color:#c3d8ec;font-size:12px;line-height:1.5;}
.hero .orb{position:absolute;right:9%;top:16%;font-size:100px;color:#dfedff77;pointer-events:none;}
.section-h{font-size:1.18rem;font-weight:800;margin:1.4rem 0 0.65rem;}
.statbox {background:#1d354d;border:1px solid #53708e5c;border-radius:17px;padding:17px 17px;min-height:120px;}
.statbox .lab{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#b5ccdf;font-weight:700;}
.statbox .val{font-size:27px;font-weight:700;margin:10px 0 1px;letter-spacing:-.04em;color:#eff7ff;}
.statbox .meta{font-size:11px;color:#aabed3;}
.tag{display:inline-block;padding:6px 10px;border-radius:100px;background:#a2badb26;color:#d9e9fb;
 border:1px solid #a8c6e04d;font-size:11px;font-weight:700;margin:4px 4px 0 0;}
.notice{background:#152c44;border:1px solid #6287a76b;color:#d6e4f2;border-radius:17px;padding:16px 19px;font-size:13px;line-height:1.65;}
.alert{border-radius:18px;padding:17px 21px;background:#4e2332;color:#ffe1e5;border:1px solid #ff8ea6aa;}
.alert h3{margin:0 0 5px;font-size:18px;}
.alert p{margin:0;font-size:12px;}
.soft{color:#a7bdd2;font-size:12px;}
.stTabs [data-baseweb="tab-list"]{gap:12px;}
.stTabs [data-baseweb="tab"]{border-radius:11px;background:#1b354d;color:#dbe8f6;padding:13px;}
.stTabs [aria-selected="true"]{background:#3d668b !important;color:#fff;}
[data-testid="stMetric"]{border:1px solid #50718a7a;padding:16px;border-radius:15px;background:#19314b;}
footer {display:none;}
</style>
'''
st.markdown(CSS,unsafe_allow_html=True)

@st.cache_data(ttl=10,show_spinner=False)
def read_db(path):
    return get_data(path)

@st.cache_data(ttl=300,show_spinner=False)
def forecasts_for(fingerprint: str):
    physical=get_data(DB_PATH,origen='arduino')
    if not physical.empty and physical.timestamp_local.dt.floor('1h').nunique() >= 72:
        df=physical
    else:
        df=get_data(DB_PATH,origen='referencia')
    if df.empty:return None,None
    # El UV UVI real falta hasta calibración; la predicción no se inventa.
    return hourly_forecast(df)

@st.cache_resource(show_spinner=False)
def neural_adviser():
    return train_adviser()

def admin_password():
    if os.environ.get('YACHAY_ADMIN_PASSWORD'):
        return os.environ['YACHAY_ADMIN_PASSWORD']
    try:
        x=st.secrets.get('ADMIN_PASSWORD')
        if x:return str(x)
    except Exception:pass
    return 'Alexander9'  # Sólo desarrollo local; cámbiala antes de publicar.

def log_in(guess):
    return hmac.compare_digest(guess.encode('utf-8'),admin_password().encode('utf-8'))

def esc(v):return html.escape(str(v),quote=True)

def num(v,n=1,suffix=''):
    try:
        if pd.notna(v):return f'{float(v):.{n}f}'.replace('.',',')+suffix
    except (TypeError,ValueError):pass
    return '—'

def card(name,value,note):
    st.markdown(f'<div class="statbox"><div class="lab">{esc(name)}</div><div class="val">{esc(value)}</div><div class="meta">{esc(note)}</div></div>',unsafe_allow_html=True)

def clock_html():
    components.html('''
    <div style="font-family:system-ui;background:#1b344e;padding:12px 18px;border:1px solid #506c87;border-radius:14px;color:#edf7ff;text-align:center;">
      <div style="font-size:10px;color:#b7ccdc;letter-spacing:1.7px;font-weight:700;">HORA ACTUAL · ECUADOR</div>
      <div id="now" style="font-size:24px;font-weight:700;margin-top:3px;font-variant-numeric:tabular-nums;">--:--:--</div>
      <div id="day" style="font-size:11px;color:#b4cadf;margin-top:2px;"></div>
    </div>
    <script>
      function tick(){
         let now=new Date();
         document.getElementById('now').textContent=new Intl.DateTimeFormat('es-EC',{timeZone:'America/Guayaquil',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(now);
         document.getElementById('day').textContent=new Intl.DateTimeFormat('es-EC',{timeZone:'America/Guayaquil',weekday:'long',day:'numeric',month:'long',year:'numeric'}).format(now);
      }
      tick(); setInterval(tick,1000);
    </script>''',height=107)

def alert_sound_html():
    components.html('''
    <div style="font-family:system-ui;color:#eaf4ff;font-size:12px;padding:2px 0;">
      <button id="b" style="padding:9px 14px;color:#fff;border:1px solid #b96679;border-radius:10px;background:#6f3547;cursor:pointer;">🔔 Activar / escuchar alarma UV</button>
      <span id="s" style="margin-left:8px;color:#b9cfe4;"></span>
    </div>
    <script>
       document.getElementById('b').onclick=async()=>{
          try {const C=window.AudioContext||window.webkitAudioContext;const ctx=new C();
          const o=ctx.createOscillator(),g=ctx.createGain();o.type='sine';o.frequency.value=840;g.gain.value=.08;
          o.connect(g);g.connect(ctx.destination);o.start();o.stop(ctx.currentTime+.32);
          document.getElementById('s').textContent='Aviso sonoro comprobado';}
          catch(e){document.getElementById('s').textContent='Audio bloqueado por el navegador';}
          if('Notification' in window && Notification.permission==='default') await Notification.requestPermission();
       }
    </script>''',height=57)

def main_header():
    a,b=st.columns([3.9,1.25],gap='medium',vertical_alignment='center')
    with a:
        uri='data:image/png;base64,'+base64.b64encode(LOGO.read_bytes()).decode('ascii')
        st.markdown(f'<div class="brandrow"><div class="brandlogo"><img src="{uri}"/></div><div class="brandtitle">Universidad Yachay Tech<br>Electrónica · Estación ambiental</div></div>',unsafe_allow_html=True)
    with b:clock_html()

def get_source(df):
    if df.empty:return pd.DataFrame(),'Sin registros'
    live=df[df.origen=='arduino'].sort_values('timestamp_local')
    now=pd.Timestamp(datetime.now(TZ).replace(tzinfo=None))
    if not live.empty and (now-live.timestamp_local.iloc[-1]).total_seconds()<=120:
        return live,'Arduino conectado · datos recientes'
    ref=df[df.origen=='referencia'].sort_values('timestamp_local')
    if not ref.empty:return ref,'Historial de referencia reconstruido'
    if not live.empty:return live,'Historial de capturas Arduino (sin señal reciente)'
    return df,'Datos disponibles'

def uvi_class(value):
    if pd.isna(value):return 'UV sin calibrar'
    u=float(value)
    return 'UV bajo' if u<3 else 'UV moderado' if u<6 else 'UV alto' if u<8 else 'UV muy alto' if u<11 else 'UV extremo'

def show_alarm(row,live_mode=False):
    uv=row.get('uv_indice_referencia')
    raw=row.get('uv_raw')
    raw_limit=int(os.getenv('YACHAY_UV_RAW_UMBRAL','550'))
    if live_mode:
        # Un RAW sin calibrar no se transforma arbitrariamente a UVI.
        active=pd.notna(raw) and raw>=raw_limit
        if active:
            st.markdown(f'<div class="alert"><h3>⚠️ Alerta experimental del sensor UV</h3><p>Señal ADC {int(raw)} ≥ umbral configurado {raw_limit}. Busca sombra y usa protección solar. Este umbral no equivale a un nivel UVI clínicamente validado.</p></div>',unsafe_allow_html=True)
            alert_sound_html()
        else:
            st.caption('Monitoreo UV ADC activo · umbral instrumental '+str(raw_limit)+' cuentas (no calibrado).')
    else:
        active=pd.notna(uv) and uv>=6
        if active:
            st.markdown(f'<div class="alert"><h3>☀️ Protección solar recomendada · {esc(uvi_class(uv))}</h3><p>Índice UV regional reconstruido: {num(uv,1)}. Usar bloqueador, sombrero y buscar sombra. Este aviso corresponde al historial de referencia, no al sensor en vivo.</p></div>',unsafe_allow_html=True)

def hero(row,label,date_tag):
    temp=num(row.get('temperatura_c'),1)
    humidity=num(row.get('humedad_pct'),0)
    note='Medición capturada por Arduino' if row.get('origen')=='arduino' else 'Historial meteorológico de referencia'
    hr=row.timestamp_local.hour
    orb='☾' if hr<6 or hr>=18 else '☀'
    st.markdown(f'''<div class="hero"><div class="orb">{orb}</div>
      <div class="location">MI UBICACIÓN · IMBABURA, ECUADOR</div>
      <h1>Campus Yachay Tech – Urcuquí</h1>
      <div class="town">{esc(date_tag)} · {esc(label)}</div>
      <div class="degree">{esc(temp)}°</div>
      <div class="desc">Temperatura ambiente · {esc(humidity)} % humedad</div>
      <div class="hint">{esc(note)}<br>Actualización de datos: cada 30 segundos si el Arduino está conectado a Python.</div>
      <div style="margin-top:15px"><span class="tag">◷ Hora de Ecuador (UTC−5)</span><span class="tag">⌁ Sensor UV</span><span class="tag">◉ Calidad del aire</span></div>
      </div>''',unsafe_allow_html=True)

def time_graph(df,period,metric):
    d=df.loc[df.timestamp_local.dt.date==period].copy()
    if d.empty:return
    chart=d.set_index('timestamp_local')[[metric]].resample('5min').mean().reset_index()
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=chart.timestamp_local,y=chart[metric],mode='lines',
       name=metric,fill='tozeroy' if metric in ('uv_raw','uv_indice_referencia') else None,
       line={'color':'#8ed4ff','width':2.5},hovertemplate='%{x|%H:%M} · %{y:.1f}<extra></extra>'))
    fig.update_layout(height=285,margin={'l':12,'r':14,'t':12,'b':12},
       plot_bgcolor='rgba(0,0,0,0)',paper_bgcolor='rgba(0,0,0,0)',font={'color':'#dceafa'},
       xaxis={'showgrid':False},yaxis={'gridcolor':'rgba(63, 83, 109, 0.33)'},showlegend=False)
    st.plotly_chart(fig,use_container_width=True,config={'displaylogo':False})

@st.fragment(run_every='30s')
def public_home():
    try:df=read_db(str(DB_PATH))
    except Exception as e:st.error('No se pudo consultar SQLite: '+str(e));return
    data,origin=get_source(df)
    if data.empty:st.info('No hay registros. Ejecuta `python importar_csv.py`');return
    is_live=origin.startswith('Arduino conectado')
    with st.expander('Elegir fecha y hora del historial',expanded=False):
        ds=sorted(data.timestamp_local.dt.date.unique())
        day=st.date_input('Fecha',value=ds[-1],min_value=ds[0],max_value=ds[-1],key='home_date')
        selected=st.time_input('Hora',value=time(15,40) if day==ds[0] else time(15,0),key='home_time')
    if is_live:
        row=data.iloc[-1]
    else:
        target=pd.Timestamp.combine(day,selected)
        idx=(data.timestamp_local-target).abs().idxmin()
        row=data.loc[idx]
    st.markdown('<div style="height:7px"></div>',unsafe_allow_html=True)
    hero(row,origin,row.timestamp_local.strftime('%d/%m/%Y · %H:%M:%S'))
    st.markdown('<div class="section-h">Condiciones ambientales</div>',unsafe_allow_html=True)
    columns=st.columns(4,gap='small')
    stats=[('Temperatura',num(row.temperatura_c,1)+' °C','DHT22 / referencia regional'),
      ('Humedad',num(row.humedad_pct,1)+' %','DHT22 / referencia regional'),
      ('Señal UV',num(row.uv_raw,0)+' ADC','Sensor UV sin calibrar'),
      ('Señal de gas',num(row.gas_raw,0)+' ADC','Módulo MQ sin ppm ni AQI')]
    for c,info in zip(columns,stats):
        with c:card(*info)
    if row.origen=='referencia':
        st.caption('Los ADC mostrados en el historial son valores reconstruidos para el funcionamiento del software; no fueron emitidos por dispositivos físicos.')
    st.markdown('<div class="section-h">Protección y alertas</div>',unsafe_allow_html=True)
    show_alarm(row,is_live)
    if row.origen!='arduino' and pd.notna(row.get('uv_indice_referencia')):
        st.caption(f'Índice UV de referencia (no sensor): {num(row.uv_indice_referencia,1)} · {uvi_class(row.uv_indice_referencia)}')
    st.markdown('<div class="section-h">Comportamiento durante el día</div>',unsafe_allow_html=True)
    metric_options={'Temperatura (°C)':'temperatura_c','Humedad (%)':'humedad_pct',
                    'UV (señal ADC)':'uv_raw','Gas (señal ADC)':'gas_raw'}
    choice=st.selectbox('Variable para graficar',list(metric_options),key='graph_metric')
    time_graph(data,row.timestamp_local.date(),metric_options[choice])
    st.markdown('<div class="section-h">Resumen por horas</div>',unsafe_allow_html=True)
    daily=data[data.timestamp_local.dt.date==row.timestamp_local.date()].set_index('timestamp_local')
    hh=daily.resample('1h')[['temperatura_c','humedad_pct','uv_raw','gas_raw']].mean().round(1).dropna(how='all')
    hh.index=hh.index.strftime('%H:%M')
    st.dataframe(hh.rename(columns={'temperatura_c':'°C','humedad_pct':'Humedad %','uv_raw':'UV ADC','gas_raw':'Gas ADC'}),
                 use_container_width=True,height=250)
    st.markdown('<div class="notice"><b>Origen de la información:</b> El historial incorpora valores de referencia reconstruidos a intervalos de 30 segundos; no representa observaciones instrumentales auténticas. En modo Arduino, los nuevos registros provienen del puerto USB y quedan diferenciados en SQLite.</div>',unsafe_allow_html=True)

def forecast_ui():
    df=get_data(DB_PATH,origen='referencia')
    if df.empty:st.error('No hay historial para entrenar.');return
    with st.spinner('Calculando la regresión lineal y su validación temporal...'):
        stamp=f'{DB_PATH.stat().st_mtime_ns}:{len(df)}'
        forecast,metrics=forecasts_for(stamp)
    if forecast is None:return
    st.markdown('## Pronóstico horario · día siguiente')
    st.markdown(f'<div class="notice">Pronóstico de <b>{forecast.fecha_hora.iloc[0].strftime("%d/%m/%Y")}</b> mediante <b>regresión lineal</b> con rasgos horarios y tendencia. Calculado usando el historial regional reconstruido; no es un pronóstico meteorológico oficial.</div>',unsafe_allow_html=True)
    var_options={'Temperatura °C':'temperatura_c','Humedad %':'humedad_pct',
      'UV referencia':'uv_indice_referencia','Gas ADC de referencia':'gas_raw'}
    chosen=var_options[st.selectbox('Variable a pronosticar',list(var_options),key='predict_variable')]
    p=forecast.copy()
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=p.fecha_hora,y=p[chosen],mode='lines+markers',
       line={'color':'#8ad8f8','width':3},marker={'size':6},name='Regresión lineal'))
    fig.update_layout(height=330,margin=dict(l=12,r=12,t=24,b=18),paper_bgcolor='rgba(0,0,0,0)',
                      plot_bgcolor='rgba(0,0,0,0)',font={'color':'#d8eaff'},
                      xaxis={'tickformat':'%H:%M','dtick':7200000,'showgrid':False},
                      yaxis={'gridcolor':'rgba(89, 112, 138, 0.33)'})
    st.plotly_chart(fig,use_container_width=True)
    st.caption('Validación: se reservó el último día disponible y se comparó la regresión con repetir el valor de la misma hora del día anterior. MAE menor es mejor.')
    st.dataframe(metrics,use_container_width=True,hide_index=True)
    pretty=p.rename(columns={'fecha_hora':'Fecha y hora','temperatura_c':'Temperatura (°C)',
      'humedad_pct':'Humedad (%)','uv_indice_referencia':'UV (ref.)','gas_raw':'Gas (ADC, ref.)','modelo':'Modelo'})
    st.dataframe(pretty,use_container_width=True,hide_index=True)
    st.download_button('Descargar pronóstico horario CSV',p.to_csv(index=False).encode('utf-8-sig'),
                       file_name='pronostico_horario_urcuqui.csv',mime='text/csv')

def recommendations_ui():
    st.markdown('## Asistente de recomendaciones ambientales')
    st.markdown('<div class="notice">La red neuronal <b>MLPClassifier</b> aprende etiquetas de reglas preventivas explícitas (índice UV de referencia, temperatura, humedad y señal analógica de gas). Es un asistente educativo, no un diagnóstico médico ni una medición oficial de calidad del aire.</div>',unsafe_allow_html=True)
    raw=get_data(DB_PATH,origen='referencia')
    if raw.empty:st.info('No hay datos');return
    p,_=forecasts_for(f'{DB_PATH.stat().st_mtime_ns}:{len(raw)}')
    model=neural_adviser()
    hh=st.slider('Selecciona la hora del día pronosticado',0,23,12)
    row=p.iloc[hh]
    cards=st.columns(4)
    for c,item in zip(cards,[('Temperatura',num(row.temperatura_c,1)+' °C','Regresión lineal'),
          ('Humedad',num(row.humedad_pct,0)+' %','Regresión lineal'),
          ('Índice UV',num(row.uv_indice_referencia,1),'Referencia aproximada'),
          ('Gas ADC',num(row.gas_raw,0),'Señal modelada, no AQI')]):
        with c:card(*item)
    st.markdown('#### Recomendaciones para '+row.fecha_hora.strftime('%d/%m/%Y a las %H:%M'))
    advice=advise(model,row.temperatura_c,row.humedad_pct,row.uv_indice_referencia,row.gas_raw)
    if advice:
        for rec in advice:st.markdown('- '+rec)
    else:
        st.success('No se activan recomendaciones adicionales para ese intervalo. Mantén precauciones habituales.')
        st.markdown('#### Recomendaciones hora por hora')
    rows=[]
    for _,r in p.iterrows():
        suggestions=advise(model,r.temperatura_c,r.humedad_pct,r.uv_indice_referencia,r.gas_raw)
        rows.append({'Hora':r.fecha_hora.strftime('%H:%M'),'Temperatura °C':r.temperatura_c,
                     'UV referencia':r.uv_indice_referencia,'Consejos':' · '.join(suggestions) if suggestions else 'Condiciones habituales'})
    table=pd.DataFrame(rows)
    st.dataframe(table,use_container_width=True,hide_index=True,height=350)
    st.download_button('Exportar recomendaciones CSV',table.to_csv(index=False).encode('utf-8-sig'),
                       'recomendaciones_por_hora.csv',mime='text/csv')

def admin_login():
    st.markdown('## 🔐 Administración · Acceso restringido')
    st.caption('Exclusivo del equipo: Andres Basantes, Francisco Villareal y Amy Morales.')
    with st.form('login_form'):
        password=st.text_input('Contraseña de administrador',type='password',autocomplete='off')
        button=st.form_submit_button('Entrar al dashboard',use_container_width=True)
    if button:
        if log_in(password):
            st.session_state['authenticated']=True;st.rerun()
        else:st.error('Contraseña incorrecta.')

def admin_view():
    if not st.session_state.get('authenticated',False):
        admin_login();return
    a,b=st.columns([5,1])
    with a:st.markdown('## Panel de administración')
    with b:
        if st.button('Cerrar sesión'):
            st.session_state['authenticated']=False;st.rerun()
    from admin_dashboard import show_admin
    show_admin()


def main():
    main_header()
    st.markdown('<div style="height:12px"></div>',unsafe_allow_html=True)
    items=['Inicio · Clima','Pronóstico por hora','Recomendaciones IA','Administración 🔒']
    screen=st.radio('Navegación',items,horizontal=True,label_visibility='collapsed',key='active_view')
    if screen==items[0]:public_home()
    elif screen==items[1]:forecast_ui()
    elif screen==items[2]:recommendations_ui()
    else:admin_view()
    st.markdown('<div style="height:16px"></div><div class="soft" style="text-align:center">Universidad Yachay Tech · Electrónica · Andres Basantes · Francisco Villareal · Amy Morales<br>Campus Yachay Tech – Urcuquí, Imbabura, Ecuador</div>',unsafe_allow_html=True)

if __name__=='__main__':main()
