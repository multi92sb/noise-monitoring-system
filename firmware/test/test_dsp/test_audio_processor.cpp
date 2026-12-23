#include <cmath>
#include <unity.h>
#include "audio_processor.h"

void setUp() {}
void tearDown() {}

void check_response(float frequency, float expected, float tolerance) {
    constexpr int sampleRate = 32000;
    constexpr int blockSize = 320;
    constexpr double pi = 3.141592653589793;
    AudioProcessor processor;
    int16_t samples[blockSize];
    double inputEnergy = 0.0;
    double outputEnergy = 0.0;

    for (int block = 0; block < 100; ++block) {
        for (int i = 0; i < blockSize; ++i) {
            int sample = block * blockSize + i;
            samples[i] = static_cast<int16_t>(16384.0 * std::sin(2 * pi * frequency * sample / sampleRate));
            if (block >= 25) {
                double normalized = samples[i] / 32768.0;
                inputEnergy += normalized * normalized;
            }
        }
        double rms = processor.processBlock(samples, blockSize);
        if (block >= 25) {
            outputEnergy += rms * rms * blockSize;
        }
    }
    TEST_ASSERT_FLOAT_WITHIN(tolerance, expected, 10.0 * std::log10(outputEnergy / inputEnergy));
}

void test_a_weighting_frequency_response() {
    check_response(100, -19.1f, 1.0f);
    check_response(1000, 0.0f, 0.5f);
    check_response(4000, 1.0f, 1.0f);
    check_response(10000, -2.5f, 1.0f);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_a_weighting_frequency_response);
    return UNITY_END();
}
