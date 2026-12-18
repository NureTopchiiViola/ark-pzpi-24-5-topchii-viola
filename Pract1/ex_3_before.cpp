#include <fstream>
#include <string>

bool write_report(const std::string& path, const std::string& data) {
    std::ofstream* out = new std::ofstream(path);
    if (!out->is_open()) {
        delete out;
        return false;
    }
    *out << data;
    if (!(*out)) {
        return false;  // Витік пам'яті та незакритий файл при ранньому виході
    }
    delete out;
    return true;
}