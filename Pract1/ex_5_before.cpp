#include <string>

// Повертає -1 як "магічний" код помилки
int parse_positive_int(const std::string& raw) {
    try {
        int val = std::stoi(raw);
        return val > 0 ? val : -1;
    } catch (...) {
        return -1;
    }
}