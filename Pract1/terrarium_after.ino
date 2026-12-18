#include <Arduino.h>
#include <stdint.h>

namespace terrarium {

constexpr uint8_t kTempSensorPin = A0;
constexpr uint8_t kHumiditySensorPin = A1;
constexpr uint8_t kHeatRelayPin = 3;
constexpr uint8_t kMistRelayPin = 4;
constexpr uint8_t kLightRelayPin = 5;
constexpr uint8_t kBoostButtonPin = 2;

constexpr bool kRelayActiveLow = true;
constexpr int kAdcMinValidRaw = 5;
constexpr int kAdcMaxValidRaw = 1018;
constexpr float kAdcMaxValue = 1023.0f;
constexpr float kReferenceVoltage = 5.0f;

constexpr float kTempOffsetVoltage = 0.5f;
constexpr float kTempScalePerVolt = 100.0f;
constexpr float kTempCalibrationOffset = 0.4f;
constexpr float kHumidityCalibrationOffset = -2.5f;
constexpr float kMinHumidityPct = 0.0f;
constexpr float kMaxHumidityPct = 100.0f;

constexpr float kTargetTempC = 28.5f;
constexpr float kTempHysteresisHalfC = 0.5f;
constexpr float kTargetHumidityPct = 65.0f;
constexpr float kHumidityLowThresholdOffset = -4.0f;
constexpr float kHumidityHighThresholdOffset = 2.0f;

constexpr unsigned long kSensorPollIntervalMs = 2000UL;
constexpr unsigned long kManualBoostDurationMs = 15000UL;
constexpr unsigned long kMistCooldownMs = 30000UL;
constexpr unsigned long kMistMaxPulseMs = 5000UL;
constexpr unsigned long kButtonDebounceMs = 40UL;
constexpr int kMaxConsecutiveSensorErrors = 3;

constexpr unsigned long kMsPerMinute = 60000UL;
constexpr unsigned long kMinutesPerDay = 1440UL;
constexpr unsigned long kLightOnMinuteOfDay = 480UL;
constexpr unsigned long kLightOffMinuteOfDay = 1200UL;

constexpr float kDefaultFallbackTempC = 25.0f;
constexpr float kDefaultFallbackHumidityPct = 50.0f;

struct SensorReading {
    float value = 0.0f;
    bool valid = false;
};

struct ControllerState {
    unsigned long lastPollMs = 0UL;
    unsigned long lastMistStartMs = 0UL;
    bool mistCycleActive = false;
    bool manualBoostActive = false;
    unsigned long manualBoostStartMs = 0UL;
    unsigned long lastButtonPressMs = 0UL;
    int consecutiveErrors = 0;
    bool safeMode = false;
    float lastKnownTempC = kDefaultFallbackTempC;
    float lastKnownHumidityPct = kDefaultFallbackHumidityPct;
};

void setRelayState(uint8_t pin, bool enabled) {
    const uint8_t level = kRelayActiveLow ? (enabled ? LOW : HIGH)
                                          : (enabled ? HIGH : LOW);
    digitalWrite(pin, level);
}

bool isValidAdcReading(int raw) {
    return raw > kAdcMinValidRaw && raw < kAdcMaxValidRaw;
}

SensorReading readTemperatureC(uint8_t pin) {
    const int raw = analogRead(pin);
    if (!isValidAdcReading(raw)) {
        return {0.0f, false};
    }
    const float voltage = (static_cast<float>(raw) / kAdcMaxValue) * kReferenceVoltage;
    const float tempC = (voltage - kTempOffsetVoltage) * kTempScalePerVolt +
                        kTempCalibrationOffset;
    return {tempC, true};
}

SensorReading readHumidityPct(uint8_t pin) {
    const int raw = analogRead(pin);
    if (!isValidAdcReading(raw)) {
        return {0.0f, false};
    }
    float humidity = (static_cast<float>(raw) / kAdcMaxValue) * kMaxHumidityPct +
                     kHumidityCalibrationOffset;
    if (humidity < kMinHumidityPct) {
        humidity = kMinHumidityPct;
    } else if (humidity > kMaxHumidityPct) {
        humidity = kMaxHumidityPct;
    }
    return {humidity, true};
}

bool isLightScheduledOn(unsigned long nowMs) {
    const unsigned long minuteOfDay = (nowMs / kMsPerMinute) % kMinutesPerDay;
    return minuteOfDay >= kLightOnMinuteOfDay && minuteOfDay < kLightOffMinuteOfDay;
}

void updateManualBoost(ControllerState& state, unsigned long nowMs) {
    if (digitalRead(kBoostButtonPin) == LOW &&
        (nowMs - state.lastButtonPressMs >= kButtonDebounceMs)) {
        state.lastButtonPressMs = nowMs;
        state.manualBoostActive = true;
        state.manualBoostStartMs = nowMs;
        Serial.println("Manual mist boost activated");
    }

    if (state.manualBoostActive &&
        (nowMs - state.manualBoostStartMs >= kManualBoostDurationMs)) {
        state.manualBoostActive = false;
        Serial.println("Manual mist boost ended");
    }
}

void updateSensors(ControllerState& state) {
    const SensorReading temp = readTemperatureC(kTempSensorPin);
    const SensorReading hum = readHumidityPct(kHumiditySensorPin);

    if (!temp.valid || !hum.valid) {
        ++state.consecutiveErrors;
        Serial.print("Sensor read error! Count: ");
        Serial.println(state.consecutiveErrors);

        if (state.consecutiveErrors >= kMaxConsecutiveSensorErrors && !state.safeMode) {
            state.safeMode = true;
            setRelayState(kHeatRelayPin, false);
            setRelayState(kMistRelayPin, false);
            state.mistCycleActive = false;
            Serial.println("SAFE MODE: heaters & mister disabled");
        }
        return;
    }

    state.consecutiveErrors = 0;
    state.safeMode = false;
    state.lastKnownTempC = temp.value;
    state.lastKnownHumidityPct = hum.value;
}

void updateHeater(const ControllerState& state) {
    if (state.safeMode) {
        setRelayState(kHeatRelayPin, false);
        return;
    }
    if (state.lastKnownTempC < kTargetTempC - kTempHysteresisHalfC) {
        setRelayState(kHeatRelayPin, true);
    } else if (state.lastKnownTempC > kTargetTempC + kTempHysteresisHalfC) {
        setRelayState(kHeatRelayPin, false);
    }
}

void updateMister(ControllerState& state, unsigned long nowMs) {
    if (state.safeMode) {
        setRelayState(kMistRelayPin, false);
        state.mistCycleActive = false;
        return;
    }
    if (state.manualBoostActive) {
        setRelayState(kMistRelayPin, true);
        return;
    }

    const float lowHumThreshold = kTargetHumidityPct + kHumidityLowThresholdOffset;
    const float highHumThreshold = kTargetHumidityPct + kHumidityHighThresholdOffset;

    const bool cooldownElapsed =
        (state.lastMistStartMs == 0UL) ||
        (nowMs - state.lastMistStartMs >= kMistCooldownMs);

    if (!state.mistCycleActive && state.lastKnownHumidityPct < lowHumThreshold &&
        cooldownElapsed) {
        state.mistCycleActive = true;
        state.lastMistStartMs = nowMs;
        setRelayState(kMistRelayPin, true);
    } else if (state.mistCycleActive &&
               (state.lastKnownHumidityPct >= highHumThreshold ||
                (nowMs - state.lastMistStartMs >= kMistMaxPulseMs))) {
        state.mistCycleActive = false;
        setRelayState(kMistRelayPin, false);
    }
}

void printTelemetry(const ControllerState& state, bool lightOn) {
    Serial.print("T=");
    Serial.print(state.lastKnownTempC, 1);
    Serial.print("C (target ");
    Serial.print(kTargetTempC, 1);
    Serial.print(") | H=");
    Serial.print(state.lastKnownHumidityPct, 1);
    Serial.print("% | Light=");
    Serial.print(lightOn ? "ON" : "OFF");
    Serial.print(" | Err=");
    Serial.println(state.consecutiveErrors);
}

void stepControlLoop(ControllerState& state, unsigned long nowMs) {
    updateManualBoost(state, nowMs);

    if (nowMs - state.lastPollMs < kSensorPollIntervalMs) {
        return;
    }
    state.lastPollMs = nowMs;

    updateSensors(state);
    const bool lightOn = isLightScheduledOn(nowMs);
    setRelayState(kLightRelayPin, lightOn);
    updateHeater(state);
    updateMister(state, nowMs);
    printTelemetry(state, lightOn);
}

}  // namespace terrarium

namespace {
terrarium::ControllerState g_controller_state;
}  // namespace

void setup() {
    Serial.begin(9600);
    pinMode(terrarium::kTempSensorPin, INPUT);
    pinMode(terrarium::kHumiditySensorPin, INPUT);
    pinMode(terrarium::kHeatRelayPin, OUTPUT);
    pinMode(terrarium::kMistRelayPin, OUTPUT);
    pinMode(terrarium::kLightRelayPin, OUTPUT);
    pinMode(terrarium::kBoostButtonPin, INPUT_PULLUP);

    terrarium::setRelayState(terrarium::kHeatRelayPin, false);
    terrarium::setRelayState(terrarium::kMistRelayPin, false);
    terrarium::setRelayState(terrarium::kLightRelayPin, false);

    Serial.println("Terrarium controller started");
}

void loop() {
    terrarium::stepControlLoop(g_controller_state, millis());
}