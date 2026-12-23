#include "audio_processor.h"
#include <cmath>

AudioProcessor::AudioProcessor(float calibrationOffset) 
    : _calibrationOffset(calibrationOffset) {
    init();
}

void AudioProcessor::init() {
    // Zero out biquad history states
    for (int i = 0; i < NUM_STAGES; i++) {
        _states[i].x1 = 0.0f;
        _states[i].x2 = 0.0f;
        _states[i].y1 = 0.0f;
        _states[i].y2 = 0.0f;
    }

    // 32 kHz matched-z A-weighting approximation. The final numerator
    // compensates high-frequency warping, and gain is normalized at 1 kHz.
    _coeffs[0] = {0.80834747f, -1.61669493f, 0.80834747f, -1.99192713f, 0.99194342f};
    _coeffs[1] = {1.0f, -2.0f, 1.0f, -1.84421133f, 0.84703229f};
    _coeffs[2] = {1.0f, 0.18f, 0.0f, -0.18246777f, 0.00832362f};
}

void AudioProcessor::setCalibrationOffset(float offset) {
    _calibrationOffset = offset;
}

float AudioProcessor::filterSample(float sample) {
    float x = sample;
    
    for (int i = 0; i < NUM_STAGES; i++) {
        // Direct Form I IIR filter difference equation
        float y = (_coeffs[i].b0 * x) + 
                  (_coeffs[i].b1 * _states[i].x1) + 
                  (_coeffs[i].b2 * _states[i].x2) - 
                  (_coeffs[i].a1 * _states[i].y1) - 
                  (_coeffs[i].a2 * _states[i].y2);

        // Shift register update
        _states[i].x2 = _states[i].x1;
        _states[i].x1 = x;
        _states[i].y2 = _states[i].y1;
        _states[i].y1 = y;

        // Current output becomes input for next stage
        x = y;
    }
    
    return x;
}

float AudioProcessor::processBlock(const int16_t* samples, size_t count) {
    if (count == 0) return 0.0f;

    double sumSq = 0.0;
    
    for (size_t i = 0; i < count; i++) {
        // Convert to normalized floating-point amplitude (-1.0 to 1.0)
        float normalized = (float)samples[i] / 32768.0f;
        
        // Pass through A-weighting filter
        float filtered = filterSample(normalized);
        
        // Sum squared values
        sumSq += (double)(filtered * filtered);
    }

    // Return the Root Mean Square (RMS) of this block
    return (float)std::sqrt(sumSq / (double)count);
}

float AudioProcessor::convertToDb(float rms) {
    // Minimum check to avoid log10(0) resulting in -infinity
    if (rms < 1e-6f) {
        rms = 1e-6f;
    }
    
    // Convert amplitude to decibels (relative to full scale) + calibration offset
    // 20 * log10(rms) is negative. We add the calibration offset to get positive dBA.
    float dbFS = 20.0f * (float)std::log10((double)rms);
    
    return dbFS + _calibrationOffset;
}
