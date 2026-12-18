#include <algorithm>
#include <cstddef>
#include <span>
#include <string_view>

std::size_t count_long_items(std::span<const std::string_view> items,
                             std::size_t min_length) noexcept {
    return static_cast<std::size_t>(std::count_if(
        items.begin(), items.end(),
        [min_length](std::string_view item) noexcept {
            return item.size() >= min_length;
        }));
}