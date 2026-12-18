#include "user_service.h"
#include <iostream>
#include <string_view>

namespace app {

constexpr int kMinValidAge = 0;

void log_user(std::string_view name, int age) {
    if (age < kMinValidAge) {
        std::cerr << "Invalid age for user: " << name << '\n';
        return;
    }
    std::cout << name << ": " << age << '\n';
}

}  // namespace app