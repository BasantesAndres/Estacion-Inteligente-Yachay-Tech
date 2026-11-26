/*
  YACHAY TECH - DHT22/AM2302 + MQ analogico + UV analogico + LCD I2C
  REAL: muestra datos en LCD y envia un JSON cada 30 segundos.
  D2: DAT DHT22; A0: AO MQ; A1: SIG UV; A4 SDA LCD; A5 SCL LCD.
  ADVERTENCIA: los valores GAS_RAW y UV_RAW no son ppm ni UVI calibrados.
  Bibliotecas: LiquidCrystal_I2C y DHT Sensor Library (Adafruit).
*/
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <DHT.h>
#include <math.h>
#define DHTPIN 2
#define DHTTYPE DHT22
#define PIN_GAS A0
#define PIN_UV A1
DHT dht(DHTPIN,DHTTYPE);
LiquidCrystal_I2C lcd(0x3F,16,2);
float temp=NAN,humidity=NAN;
int uvRaw=0,gasRaw=0;
unsigned long lastCollect=0,lastLCD=0;
const unsigned long COLLECT_MS=30000UL;
const unsigned long LCD_MS=3000UL;
byte screenId=0;
void sampleSensors(){
  temp=dht.readTemperature();
  humidity=dht.readHumidity();
  uvRaw=analogRead(PIN_UV);
  gasRaw=analogRead(PIN_GAS);
}
void serialJSON(){
  Serial.print(F("{\"temperatura_c\":"));
  if(isnan(temp))Serial.print(F("null"));else Serial.print(temp,2);
  Serial.print(F(",\"humedad_pct\":"));
  if(isnan(humidity))Serial.print(F("null"));else Serial.print(humidity,2);
  Serial.print(F(",\"uv_raw\":")); Serial.print(uvRaw);
  Serial.print(F(",\"gas_raw\":"));Serial.print(gasRaw);
  Serial.println(F("}"));
}
void lcdUpdate(){
  lcd.clear();
  if(screenId==0){
    lcd.setCursor(0,0);lcd.print(F("TEMP: "));
    if(isnan(temp))lcd.print(F("ERROR"));else{lcd.print(temp,1);lcd.print(F(" C"));}
    lcd.setCursor(0,1);lcd.print(F("HUM: "));
    if(isnan(humidity))lcd.print(F("ERROR"));else{lcd.print(humidity,1);lcd.print(F(" %"));}
  }else if(screenId==1){
    lcd.setCursor(0,0);lcd.print(F("RADIACION UV"));
    lcd.setCursor(0,1);lcd.print(F("ADC: "));lcd.print(uvRaw);
  }else{
    lcd.setCursor(0,0);lcd.print(F("CALIDAD DE AIRE"));
    lcd.setCursor(0,1);lcd.print(F("GAS ADC: "));lcd.print(gasRaw);
  }
  screenId=(screenId+1)%3;
}
void setup(){
  Serial.begin(9600);
  dht.begin();
  lcd.init(); lcd.backlight();lcd.clear();
  lcd.setCursor(0,0);lcd.print(F("YACHAY TECH"));
  lcd.setCursor(0,1);lcd.print(F("ESTACION IOT"));
  delay(2100);
  sampleSensors();serialJSON();lcdUpdate();
  lastCollect=millis();lastLCD=millis();
}
void loop(){
  unsigned long now=millis();
  if(now-lastCollect>=COLLECT_MS){
    lastCollect=now;sampleSensors();serialJSON();
  }
  if(now-lastLCD>=LCD_MS){
    lastLCD=now;lcdUpdate();
  }
}
