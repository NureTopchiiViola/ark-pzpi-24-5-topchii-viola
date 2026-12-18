#include <Arduino.h>

constexpr int PIN_TEMP_SENSOR = A0;
constexpr int PIN_HUM_SENSOR = A1;
constexpr int PIN_HEAT_RELAY = 3;
constexpr int PIN_MIST_RELAY = 4;
constexpr int PIN_LIGHT_RELAY = 5;
constexpr int PIN_BOOST_BUTTON = 2;

constexpr unsigned long SERIAL_BAUD_RATE = 9600UL;
constexpr int SERIAL_DECIMAL_PLACES = 1;
constexpr int ADC_FAULT_LOW_THRESHOLD = 5;
constexpr int ADC_FAULT_HIGH_THRESHOLD = 1018;
constexpr float ADC_MAX_VALUE = 1023.0f;
constexpr float ADC_REF_VOLTAGE = 5.0f;

constexpr float SENSOR_ERROR_CODE = -999.0f;
constexpr float SENSOR_ERROR_THRESHOLD = -100.0f;
constexpr float TEMP_ZERO_OFFSET_V = 0.5f;
constexpr float TEMP_VOLT_TO_CELSIUS = 100.0f;
constexpr float TEMP_CALIBRATION_OFFSET_C = 0.4f;
constexpr float HUM_SCALE_PERCENT = 100.0f;
constexpr float HUM_CALIBRATION_OFFSET_PCT = 2.5f;
constexpr float HUM_MIN_PCT = 0.0f;
constexpr float HUM_MAX_PCT = 100.0f;

constexpr float DEFAULT_TARGET_TEMP_C = 28.5f;
constexpr float DEFAULT_TARGET_HUM_PCT = 65.0f;
constexpr float INITIAL_GOOD_TEMP_C = 25.0f;
constexpr float INITIAL_GOOD_HUM_PCT = 50.0f;
constexpr float TEMP_HYSTERESIS_HALF_C = 0.5f;
constexpr float HUM_MIST_ON_DELTA_PCT = 4.0f;
constexpr float HUM_MIST_OFF_DELTA_PCT = 2.0f;

constexpr int MAX_SENSOR_ERRORS = 3;
constexpr unsigned long BUTTON_DEBOUNCE_MS = 40UL;
constexpr unsigned long MANUAL_BOOST_DURATION_MS = 15000UL;
constexpr unsigned long SENSOR_READ_INTERVAL_MS = 2000UL;
constexpr unsigned long MIST_COOLDOWN_MS = 30000UL;
constexpr unsigned long MIST_MAX_PULSE_MS = 5000UL;
constexpr unsigned long LOOP_IDLE_DELAY_MS = 10UL;

constexpr unsigned long MS_PER_MINUTE = 60000UL;
constexpr unsigned long MINUTES_PER_DAY = 1440UL;
constexpr unsigned long LIGHT_ON_MINUTE = 480UL;   // 08:00
constexpr unsigned long LIGHT_OFF_MINUTE = 1200UL; // 20:00

float targetTemp = DEFAULT_TARGET_TEMP_C;
float targetHum = DEFAULT_TARGET_HUM_PCT;
unsigned long lastRead = 0;
unsigned long lastMist = 0;
bool manualBoost = false;
unsigned long boostUntil = 0;
int errCount = 0;
float lastGoodT = INITIAL_GOOD_TEMP_C;
float lastGoodH = INITIAL_GOOD_HUM_PCT;

class ActiveLowPinBackend {
public:
  explicit ActiveLowPinBackend(int pin) : pin_(pin) {}

  void begin() {
    pinMode(pin_, OUTPUT);
    digitalWrite(pin_, HIGH);
  }

  void writeLevel(bool active) {
    digitalWrite(pin_, active ? LOW : HIGH);
  }

private:
  int pin_;
};

class RelayDriver : public ActiveLowPinBackend {
public:
  explicit RelayDriver(int pin) : ActiveLowPinBackend(pin) {}

  void setState(bool active) {
    writeLevel(active);
  }
};

RelayDriver heatDriver(PIN_HEAT_RELAY);
RelayDriver mistDriver(PIN_MIST_RELAY);
RelayDriver lightDriver(PIN_LIGHT_RELAY);

float readTempC() {
  int raw = analogRead(PIN_TEMP_SENSOR);
  if (raw <= ADC_FAULT_LOW_THRESHOLD || raw >= ADC_FAULT_HIGH_THRESHOLD) {
    return SENSOR_ERROR_CODE;
  }
  float voltage = raw * (ADC_REF_VOLTAGE / ADC_MAX_VALUE);
  return (voltage - TEMP_ZERO_OFFSET_V) * TEMP_VOLT_TO_CELSIUS + TEMP_CALIBRATION_OFFSET_C;
}

float readHumPct() {
  int raw = analogRead(PIN_HUM_SENSOR);
  if (raw <= ADC_FAULT_LOW_THRESHOLD || raw >= ADC_FAULT_HIGH_THRESHOLD) {
    return SENSOR_ERROR_CODE;
  }
  float hum = (raw / ADC_MAX_VALUE) * HUM_SCALE_PERCENT - HUM_CALIBRATION_OFFSET_PCT;
  if (hum < HUM_MIN_PCT) hum = HUM_MIN_PCT;
  if (hum > HUM_MAX_PCT) hum = HUM_MAX_PCT;
  return hum;
}

void updateManualBoost(unsigned long now) {
  if (manualBoost && now > boostUntil) {
    manualBoost = false;
    Serial.println("Manual mist boost ended");
  }
}

bool isManualBoostActive(unsigned long now) {
  return manualBoost && now <= boostUntil;
}

void updateTempState(float rawTemp) {
  if (rawTemp < SENSOR_ERROR_THRESHOLD) {
    errCount++;
    Serial.print("Sensor read error! Count: ");
    Serial.println(errCount);

    if (errCount >= MAX_SENSOR_ERRORS) {
      heatDriver.setState(false);
      mistDriver.setState(false);
      Serial.println("SAFE MODE: heaters & mister disabled");
    }
    return;
  }

  errCount = 0;
  lastGoodT = rawTemp;
}

float getEffectiveTemp() {
  return lastGoodT;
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
  Serial.begin(SERIAL_BAUD_RATE);
  pinMode(PIN_TEMP_SENSOR, INPUT);
  pinMode(PIN_HUM_SENSOR, INPUT);
  pinMode(PIN_BOOST_BUTTON, INPUT_PULLUP);

  heatDriver.begin();
  mistDriver.begin();
  lightDriver.begin();

  Serial.println("Terrarium controller started");
}

void loop() {
  unsigned long now = millis();

  if (digitalRead(PIN_BOOST_BUTTON) == LOW) {
    delay(BUTTON_DEBOUNCE_MS); // простий антидребезг
    if (digitalRead(PIN_BOOST_BUTTON) == LOW) {
      manualBoost = true;
      boostUntil = now + MANUAL_BOOST_DURATION_MS;
      Serial.println("Manual mist boost activated");
    }
  }

  updateManualBoost(now);
  bool boostActive = isManualBoostActive(now);

  if (now - lastRead >= SENSOR_READ_INTERVAL_MS) {
    lastRead = now;

    float rawTemp = readTempC();
    updateTempState(rawTemp);
    float t = getEffectiveTemp();

    float h = readHumPct();
    if (h < SENSOR_ERROR_THRESHOLD) {
      h = lastGoodH;
    } else {
      lastGoodH = h;
    }

    unsigned long mins = now / MS_PER_MINUTE;
    unsigned long dayMin = mins % MINUTES_PER_DAY;
    bool lightOn = (dayMin >= LIGHT_ON_MINUTE && dayMin < LIGHT_OFF_MINUTE);
    setLight(lightOn);

    if (errCount < MAX_SENSOR_ERRORS) {
      if (t < targetTemp - TEMP_HYSTERESIS_HALF_C) {
        setHeat(true);
      } else if (t > targetTemp + TEMP_HYSTERESIS_HALF_C) {
        setHeat(false);
      }
    }

    if (boostActive) {
      setMist(true);
    } else if (errCount < MAX_SENSOR_ERRORS &&
               h < targetHum - HUM_MIST_ON_DELTA_PCT &&
               (now - lastMist >= MIST_COOLDOWN_MS || lastMist == 0)) {
      setMist(true);
      lastMist = now;
    } else if (h >= targetHum + HUM_MIST_OFF_DELTA_PCT ||
               (now - lastMist >= MIST_MAX_PULSE_MS && lastMist > 0)) {
      setMist(false);
    }

    Serial.print("T=");
    Serial.print(t, SERIAL_DECIMAL_PLACES);
    Serial.print("C (target ");
    Serial.print(targetTemp, SERIAL_DECIMAL_PLACES);
    Serial.print(") | H=");
    Serial.print(h, SERIAL_DECIMAL_PLACES);
    Serial.print("% | Light=");
    Serial.print(lightOn ? "ON" : "OFF");
    Serial.print(" | Err=");
    Serial.println(errCount);
  }

  delay(LOOP_IDLE_DELAY_MS);
}