#include <charconv>
#include <expected>
#include <string_view>
#include <system_error>

enum class ParseError {
    InvalidFormat,
    NotPositive
};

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