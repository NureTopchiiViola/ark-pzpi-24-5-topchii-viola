#include <iostream>
#include <memory>
#include <string>
#include <string_view>

struct SensorChannel {
    std::string name;
    int pin;

    SensorChannel(std::string channel_name, int channel_pin)
        : name(std::move(channel_name)), pin(channel_pin) {}

    ~SensorChannel() {
        std::cout << "Released channel: " << name << '\n';
    }
};

void inspect_channel(const SensorChannel& channel) {
    std::cout << "Channel '" << channel.name << "' on pin " << channel.pin << '\n';
}

int main() {
    auto temp_channel = std::make_unique<SensorChannel>("Temperature", 14);
    inspect_channel(*temp_channel);
    return 0;
}