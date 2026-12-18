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

class ActiveLowPinBackend {
public:
  explicit ActiveLowPinBackend(int pin) : pin_(pin) {}

  void begin() {
    pinMode(pin_, OUTPUT);
    digitalWrite(pin_, HIGH); // щоб на старті не клацало
  }

  void writeLevel(bool active) {
    digitalWrite(pin_, active ? LOW : HIGH);
  }

private:
  int pin_;
};

class RelayDriver {
public:
  explicit RelayDriver(ActiveLowPinBackend& backend) : backend_(backend) {}

  void begin() {
    backend_.begin();
  }

  void setState(bool active) {
    backend_.writeLevel(active);
  }

private:
  ActiveLowPinBackend& backend_;
};

ActiveLowPinBackend heatBackend(3);
ActiveLowPinBackend mistBackend(4);
ActiveLowPinBackend lightBackend(5);

RelayDriver heatDriver(heatBackend);
RelayDriver mistDriver(mistBackend);
RelayDriver lightDriver(lightBackend);

// читання LM35
float readTempC() {
  int raw = analogRead(tPin);
  if (raw <= 5 || raw >= 1018) {
    return -999.0;
  }
  float voltage = raw * (5.0 / 1023.0);
  // умовний перерахунок у градуси з поправкою
  return (voltage - 0.5) * 100.0 + 0.4;
}

// читання вологості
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

bool isBoostActiveAndConsume(unsigned long now) {
  if (manualBoost && now > boostUntil) {
    manualBoost = false;
    Serial.println("Manual mist boost ended");
    return false;
  }
  return manualBoost;
}

// тягне температуру і рахує збої
float readTempAndHandleFaults() {
  float t = readTempC();
  if (t < -100.0) {
    errCount++;
    Serial.print("Sensor read error! Count: ");
    Serial.println(errCount);

    if (errCount >= 3) {
      heatDriver.setState(false);
      mistDriver.setState(false);
      Serial.println("SAFE MODE: heaters & mister disabled");
    }
    return lastGoodT;
  }

  errCount = 0;
  lastGoodT = t;
  return t;
}

void setHeat(bool on) {
  heatDriver.setState(on);
}

void setMist(bool on) {
  mistDriver.setState(on);
}

void setLight(bool on) {
  lightDriver.setState(on);
}

void setup() {
  Serial.begin(9600);
  pinMode(tPin, INPUT);
  pinMode(hPin, INPUT);
  pinMode(btnPin, INPUT_PULLUP);

  heatDriver.begin();
  mistDriver.begin();
  lightDriver.begin();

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

  bool boostActive = isBoostActiveAndConsume(now);

  if (now - lastRead >= 2000UL) {
    lastRead = now;

    float t = readTempAndHandleFaults();
    float h = readHumPct();

    if (h < -100.0) {
      h = lastGoodH;
    } else {
      lastGoodH = h;
    }

    unsigned long mins = now / 60000UL;
    unsigned long dayMin = mins % 1440UL;
    bool lightOn = (dayMin >= 480UL && dayMin < 1200UL);
    setLight(lightOn);

    // керування нагрівом з гістерезисом 1.0 градус
    if (errCount < 3) {
      if (t < targetTemp - 0.5) {
        setHeat(true);
      } else if (t > targetTemp + 0.5) {
        setHeat(false);
      }
    }

    // зволоження. ручний буст або сухе повітря + пауза між циклами 30 сек
    if (boostActive) {
      setMist(true);
    } else if (errCount < 3 && h < targetHum - 4.0 && (now - lastMist >= 30000UL || lastMist == 0)) {
      setMist(true);
      lastMist = now;
    } else if (h >= targetHum + 2.0 || (now - lastMist >= 5000UL && lastMist > 0)) {
      setMist(false);
    }

    // вивід статусу
    Serial.print("T=");
    Serial.print(t, 1);
    Serial.print("C (target ");
    Serial.print(targetTemp, 1);
    Serial.print(") | H=");
    Serial.print(h, 1);
    Serial.print("% | Light=");
    Serial.print(lightOn ? "ON" : "OFF");
    Serial.print(" | Err=");
    Serial.println(errCount);
  }

  // пауза для розвантаження циклу
  delay(10);
}