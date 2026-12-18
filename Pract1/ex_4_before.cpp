#include <string>
#include <vector>

int count_long_items(std::vector<std::string> items, int min_len) {
    int c = 0;
    for (size_t i = 0; i < items.size(); ++i) {
        if (static_cast<int>(items[i].size()) >= min_len) {
            c++;
        }
    }
    return c;
}