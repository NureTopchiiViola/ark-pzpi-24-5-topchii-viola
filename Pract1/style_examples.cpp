#include <algorithm>
#include <charconv>
#include <cstddef>
#include <expected>
#include <fstream>
#include <iostream>
#include <span>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>

namespace style_examples {

constexpr int kMinValidAge = 0;
constexpr double kAnnualInterestRate = 0.05;
constexpr int kMonthsInYear = 12;
constexpr std::size_t kMinItemLength = 4;

enum class ParseError {
    InvalidFormat,
    NotPositive
};

void log_user(std::string_view name, int age) {
    if (age < kMinValidAge) {
        std::cerr << "Invalid age for user: " << name << '\n';
        return;
    }
    std::cout << name << ": " << age << '\n';
}

double calculate_accrued_interest(double principal, int months) {
    const double years = static_cast<double>(months) / kMonthsInYear;
    return principal * kAnnualInterestRate * years;
}

bool write_report(const std::string& path, std::string_view data) {
    std::ofstream out(path);
    if (!out.is_open()) {
        return false;
    }
    out << data;
    return static_cast<bool>(out);
}

std::size_t count_long_items(std::span<const std::string_view> items,
                             std::size_t min_length) noexcept {
    return static_cast<std::size_t>(std::count_if(
        items.begin(), items.end(),
        [min_length](std::string_view item) noexcept {
            return item.size() >= min_length;
        }));
}

std::expected<int, ParseError> parse_positive_int(std::string_view raw) {
    int value = 0;
    const auto* begin = raw.data();
    const auto* end = raw.data() + raw.size();
    const auto [ptr, ec] = std::from_chars(begin, end, value);

    if (ec != std::errc{} || ptr != end) {
        return std::unexpected(ParseError::InvalidFormat);
    }
    if (value <= 0) {
        return std::unexpected(ParseError::NotPositive);
    }
    return value;
}

}  // namespace style_examples

int main() {
    style_examples::log_user("Student", 20);

    const double interest =
        style_examples::calculate_accrued_interest(1000.0, 6);
    std::cout << "Accrued interest: " << interest << '\n';

    const std::vector<std::string_view> tags = {"cpp", "raii", "span", "const"};
    const std::size_t long_count = style_examples::count_long_items(
        tags, style_examples::kMinItemLength);
    std::cout << "Long tags count: " << long_count << '\n';

    if (const auto parsed = style_examples::parse_positive_int("42")) {
        std::cout << "Parsed value: " << *parsed << '\n';
    } else {
        std::cerr << "Failed to parse positive integer\n";
    }

    style_examples::write_report("demo_report.txt", "Clean C++23 example\n");
    return 0;
}