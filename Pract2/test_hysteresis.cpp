#include <cassert>
#include <cmath>

namespace terrarium_test {

constexpr float kTargetTempC = 28.5f;
constexpr float kHysteresisHalfC = 0.5f;

bool should_enable_heater(float current_temp_c, bool currently_enabled) {
    if (current_temp_c < kTargetTempC - kHysteresisHalfC) {
        return true;
    }
    if (current_temp_c > kTargetTempC + kHysteresisHalfC) {
        return false;
    }
    return currently_enabled;
}

bool nearly_equal(float a, float b) {
    return std::fabs(a - b) < 1e-5f;
}

void run_tests() {
    // Нижче нижньої межі (28.0 C) нагрів має вмикатися
    assert(should_enable_heater(27.8f, false) == true);

    // У межах гістерезису стан не змінюється (уникаємо частих перемикань)
    assert(should_enable_heater(28.3f, false) == false);
    assert(should_enable_heater(28.7f, true) == true);

    // Вище верхньої межі (29.0 C) нагрів має вимикатися
    assert(should_enable_heater(29.2f, true) == false);

    // Перевірка допоміжної функції порівняння чисел з рухомою комою
    assert(nearly_equal(28.0f, kTargetTempC - kHysteresisHalfC));
}

}  // namespace terrarium_test

int main() {
    terrarium_test::run_tests();
    return 0;
}