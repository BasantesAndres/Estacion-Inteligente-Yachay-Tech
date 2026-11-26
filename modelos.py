"""Pronóstico horario (regresión lineal) y asesor MLP; no mediciones observadas."""
from __future__ import annotations
import warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

VARIABLES=['temperatura_c','humedad_pct','uv_indice_referencia','gas_raw']

def hourly(df):
    if df.empty: return pd.DataFrame()
    d=df.copy().set_index('timestamp_local').sort_index()
    cols=[v for v in VARIABLES if v in d.columns]
    return d[cols].resample('1h').mean().dropna(subset=['temperatura_c','humedad_pct'])

def features(dts):
    dts=pd.DatetimeIndex(dts)
    hour=dts.hour.to_numpy()+dts.minute.to_numpy()/60
    days=(dts - dts.min()).total_seconds()/86400
    return np.column_stack([
        np.ones(len(dts)),
        days,
        np.sin(2*np.pi*hour/24),np.cos(2*np.pi*hour/24),
        np.sin(4*np.pi*hour/24),np.cos(4*np.pi*hour/24),
        np.sin(6*np.pi*hour/24),np.cos(6*np.pi*hour/24)
    ])

def hourly_forecast(df):
    """Entrena, evalúa con bloque temporal final y pronostica 24h próximas."""
    data=hourly(df)
    if len(data)<72:
        raise ValueError('Se necesitan al menos 72 horas históricas para entrenar la regresión.')
    X=features(data.index)
    horizon=data.index[-1].normalize()+pd.Timedelta(days=1)
    next_times=pd.date_range(horizon,periods=24,freq='1h')
    # Usar el mismo origen temporal para entrenamiento y predicción.
    combined=pd.DatetimeIndex(list(data.index)+list(next_times))
    Xall=features(combined)
    Xnext=Xall[-24:]
    cutoff=data.index[-1].normalize()
    tr=data.index<cutoff
    val=~tr
    scores=[]
    out=pd.DataFrame({'fecha_hora':next_times})
    for k in VARIABLES:
        if k not in data.columns or data[k].notna().sum()<72:
            out[k]=np.nan
            continue
        y=data[k].ffill().bfill().to_numpy()
        try:
            model_test=LinearRegression().fit(X[tr],y[tr])
            pred_test=model_test.predict(X[val])
            val_dates=data.index[val]
            # Persistencia a 24h, por rango horario en vez de mezclar días.
            before=data[k].reindex(val_dates-pd.Timedelta(days=1)).to_numpy()
            mask=np.isfinite(before)
            baseline=mean_absolute_error(y[val][mask],before[mask]) if mask.any() else np.nan
            scores.append({'variable':k,'MAE_lineal':round(mean_absolute_error(y[val],pred_test),3),
                           'MAE_dia_anterior':round(baseline,3) if np.isfinite(baseline) else np.nan})
        except ValueError:
            pass
        model=LinearRegression().fit(X,y)
        pred=model.predict(Xnext)
        if k=='temperatura_c':pred=np.clip(pred,5,38)
        if k=='humedad_pct':pred=np.clip(pred,10,100)
        if k=='gas_raw':pred=np.clip(pred,0,1023)
        if k=='uv_indice_referencia':
            pred=np.clip(pred,0,15)
            h=next_times.hour+next_times.minute/60
            pred=np.where((h>=5+55/60)&(h<=18+5/60),pred,0)
        out[k]=np.round(pred,2)
    # UV crudo es una señal electrónica no calibrada. Se usa solamente
    # la variable de referencia de UV para recomendaciones ilustrativas.
    out['modelo']='regresion_lineal_horaria'
    return out,pd.DataFrame(scores)

ADVICE_KEYS=['proteccion_solar','cubrir_cabeza','hidratacion','buscar_sombra','vigilar_calidad_aire']
ADVICE={
 'proteccion_solar':'Aplicar bloqueador solar FPS 50+ y reaplicarlo según indicación.',
 'cubrir_cabeza':'Usar gorra de ala ancha y ropa protectora.',
 'hidratacion':'Llevar agua y mantenerse hidratado.',
 'buscar_sombra':'Buscar sombra o utilizar sombrilla; evitar exposición directa prolongada.',
 'vigilar_calidad_aire':'Verificar el aire y favorecer ventilación; no interpretar el sensor MQ como CO₂ ni AQI. Si hay humo, usar protección apropiada y reducir exposición.',
}

def safety_labels(temperature,humidity,uv,gas):
    """Etiquetas transparentes para entrenar; reglas no equivalen a consejo médico."""
    uv=float(uv) if pd.notna(uv) else 0.0
    return np.array([uv>=3,uv>=6,temperature>=24 or humidity<45,uv>=8,gas>=420],dtype=int)

def neural_forecast(df):
    """Segunda referencia numérica con MLPRegressor; no reemplaza a la regresión lineal."""
    data=hourly(df)
    if len(data)<72:raise ValueError('Historial insuficiente para MLPRegressor')
    future=pd.date_range(data.index[-1].normalize()+pd.Timedelta(days=1),periods=24,freq='1h')
    alltime=pd.DatetimeIndex(list(data.index)+list(future))
    X=features(alltime)
    Xtrain=X[:len(data)]
    out=pd.DataFrame({'fecha_hora':future})
    val=data.index>=data.index[-1].normalize()
    errors=[]
    for var in VARIABLES:
        y=data[var].ffill().bfill().to_numpy()
        if not np.isfinite(y).all():continue
        val_scale=StandardScaler().fit(y[~val].reshape(-1,1))
        model=Pipeline([('xscale',StandardScaler()),
          ('mlp',MLPRegressor(hidden_layer_sizes=(32,16),max_iter=650,
                random_state=42,early_stopping=True,learning_rate_init=.005,
                n_iter_no_change=25))])
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            model.fit(Xtrain[~val],val_scale.transform(y[~val].reshape(-1,1)).ravel())
            estimated=val_scale.inverse_transform(model.predict(Xtrain[val]).reshape(-1,1)).ravel()
            errors.append({'variable':var,'MAE_MLP':round(mean_absolute_error(y[val],estimated),3)})
            full_scale=StandardScaler().fit(y.reshape(-1,1))
            model.fit(Xtrain,full_scale.transform(y.reshape(-1,1)).ravel())
            prediction=full_scale.inverse_transform(model.predict(X[-24:]).reshape(-1,1)).ravel()
        if var=='temperatura_c':prediction=np.clip(prediction,5,38)
        if var=='humedad_pct':prediction=np.clip(prediction,0,100)
        if var=='gas_raw':prediction=np.clip(prediction,0,1023)
        if var=='uv_indice_referencia':
            hours=future.hour
            prediction=np.where((hours>=6)&(hours<19),np.clip(prediction,0,15),0)
        out[var]=np.round(prediction,2)
    return out,pd.DataFrame(errors)


def train_adviser(seed=2026):
    # Entrenamiento supervisado sobre política explícita, NO diagnósticos médicos.
    rg=np.random.default_rng(seed)
    n=3400
    X=np.column_stack([rg.uniform(9,33,n),rg.uniform(28,99,n),rg.uniform(0,14,n),rg.uniform(110,800,n)])
    y=np.vstack([safety_labels(*row) for row in X])
    model=Pipeline([
        ('scaler',StandardScaler()),
        ('nn',MLPClassifier(hidden_layer_sizes=(24,16),random_state=seed,
                            max_iter=380,learning_rate_init=.004,early_stopping=True,
                            validation_fraction=.15,n_iter_no_change=18))])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        model.fit(X,y)
    return model

def advise(model,temp,hum,uv,gas):
    vals=[float(temp) if pd.notna(temp) else 18.,float(hum) if pd.notna(hum) else 70.,
          float(uv) if pd.notna(uv) else 0.,float(gas) if pd.notna(gas) else 240.]
    learned=np.asarray(model.predict(np.asarray(vals,dtype=float).reshape(1,-1))[0],dtype=int)
    # La interfaz puede mostrar el pronóstico neuronal, pero no eliminar medidas
    # de prevención mínimas por un fallo de clasificación.
    guard=safety_labels(*vals)
    outputs=np.maximum(learned,guard)
    return [ADVICE[k] for k,active in zip(ADVICE_KEYS,outputs) if active]

if __name__=='__main__':
    from db import get_data
    f,metrics=hourly_forecast(get_data(origen='referencia'))
    print(f.head(3).to_string(index=False));print(metrics.to_string(index=False))
    train_adviser();print('MLP entrenada.')
