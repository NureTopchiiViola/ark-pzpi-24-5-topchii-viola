#include <fstream>
#include <string>
#include <string_view>

bool write_report(const std::string& path, std::string_view data) {
    std::ofstream out(path);
    if (!out.is_open()) {
        return false;
    }
    out << data;
    return static_cast<bool>(out);
}  // Деструктор std::ofstream автоматично коректно завершує роботу з файлом