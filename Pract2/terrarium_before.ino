#include <Arduino.h>

// піни
int tPin = A0;
int hPin = A1;
int heatRelay = 3;
int mistRelay = 4;
int lightRelay = 5;
int btnPin = 2;

// налаштування
float targetTemp = 28.5;
float targetHum = 65.0;
unsigned long lastRead = 0;
unsigned long lastMist = 0;
bool manualBoost = false;
unsigned long boostUntil = 0;
int errCount = 0;
float lastGoodT = 25.0;
float lastGoodH = 50.0;

// читання LM35
float readTempC() {
  int raw = analogRead(tPin);
  if (raw <= 5 || raw >= 1018) {
    return -999.0; // Помилка лінії/датчика
  }
  float voltage = raw * (5.0 / 1023.0);
  // умовний перерахунок у градуси з поправкою
  float temp = (voltage - 0.5) * 100.0 + 0.4;
  return temp;
}

// Читання вологості
float readHumPct() {
  int raw = analogRead(hPin);
  if (raw <= 5 || raw >= 1018) {
    return -999.0;
  }
  float hum = (raw / 1023.0) * 100.0 - 2.5;
  if (hum < 0) hum = 0;
  if (hum > 100) hum = 100;
  return hum;
}

void setHeat(bool on) {
  // Реле активне низьким рівнем але тут це не всюди враховано однаково
  if (on) {
    digitalWrite(heatRelay, LOW);
  } else {
    digitalWrite(heatRelay, HIGH);
  }
}

void setMist(bool on) {
  if (on) {
    digitalWrite(mistRelay, LOW);
  } else {
    digitalWrite(mistRelay, HIGH);
  }
}

void setLight(bool on) {
  if (on) {
    digitalWrite(lightRelay, LOW);
  } else {
    digitalWrite(lightRelay, HIGH);
  }
}

void setup() {
  Serial.begin(9600);
  pinMode(tPin, INPUT);
  pinMode(hPin, INPUT);
  pinMode(heatRelay, OUTPUT);
  pinMode(mistRelay, OUTPUT);
  pinMode(lightRelay, OUTPUT);
  pinMode(btnPin, INPUT_PULLUP);

  // Початкове вимкнення реле
  digitalWrite(heatRelay, HIGH);
  digitalWrite(mistRelay, HIGH);
  digitalWrite(lightRelay, HIGH);

  Serial.println("Terrarium controller started");
}

void loop() {
  unsigned long now = millis();


  if (digitalRead(btnPin) == LOW) {
    delay(40); // простий антидребезг
    if (digitalRead(btnPin) == LOW) {
      manualBoost = true;
      boostUntil = now + 15000UL;
      Serial.println("Manual mist boost activated");
    }
  }

  if (manualBoost && now > boostUntil) {
    manualBoost = false;
    Serial.println("Manual mist boost ended");
  }

  // Опитування датчиків кожні 2000 мс
  if (now - lastRead >= 2000UL) {
    lastRead = now;

    float t = readTempC();
    float h = readHumPct();

    if (t < -100.0 || h < -100.0) {
      errCount++;
      Serial.print("Sensor read error! Count: ");
      Serial.println(errCount);

      // Якщо помилок забагато вимикаємо нагрів і туман для безпеки
      if (errCount >= 3) {
        setHeat(false);
        setMist(false);
        Serial.println("SAFE MODE: heaters & mister disabled");
      }
      t = lastGoodT;
      h = lastGoodH;
    } else {
      errCount = 0;
      lastGoodT = t;
      lastGoodH = h;
    }

    // вмикаємо з 8:00 до 20:00 через хвилини від старту 
    unsigned long mins = now / 60000UL;
    unsigned long dayMin = mins % 1440UL;
    if (dayMin >= 480UL && dayMin < 1200UL) {
      setLight(true);
    } else {
      setLight(false);
    }

    // керування нагрівом з гістерезисом 1.0 градус
    if (t < targetTemp - 0.5) {
      setHeat(true);
    } else if (t > targetTemp + 0.5) {
      setHeat(false);
    }

    // зволоження: ручний буст або сухе повітря + пауза між циклами 30 сек
    if (manualBoost) {
      setMist(true);
    } else if (h < targetHum - 4.0 && (now - lastMist >= 30000UL || lastMist == 0)) {
      setMist(true);
      lastMist = now;
    } else if (h >= targetHum + 2.0 || (now - lastMist >= 5000UL && lastMist > 0)) {
      setMist(false);
    }

    // Вивід статусу в монітор порту
    Serial.print("T=");
    Serial.print(t, 1);
    Serial.print("C (target ");
    Serial.print(targetTemp, 1);
    Serial.print(") | H=");
    Serial.print(h, 1);
    Serial.print("% | Light=");
    Serial.print((dayMin >= 480UL && dayMin < 1200UL) ? "ON" : "OFF");
    Serial.print(" | Err=");
    Serial.println(errCount);
  }

  // пауза для розвантаження циклу
  delay(10);
}