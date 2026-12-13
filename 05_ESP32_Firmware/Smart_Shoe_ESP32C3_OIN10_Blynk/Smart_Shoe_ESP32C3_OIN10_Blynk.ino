/**
 * Smart Shoe Unified Fall Detection Firmware (ESP32-C3 Super Mini)
 * OIN-10 Decision Tree + Temporal & Stillness Verification + Blynk IoT + NEO-6M GPS
 *
 * Target Hardware (ESP32-C3 Super Mini):
 *  - 4x Plantar FSRs on ADC1 pins: Heel=0 (V0), Mid=1 (V1), Toe=2 (V2), Fore=3 (V3), 12-bit (0-4095)
 *  - MPU6050 / MPU6500 (supports WHO_AM_I 0x68 and 0x70) on I2C SDA=6, SCL=7 @ 100 kHz, addr 0x68
 *    Range: +/-16g (2048 LSB/g), +/-2000 dps (16.4 LSB/dps), 42 Hz DLPF
 *  - NEO-6M GPS on HardwareSerial(1) @ 9600 baud (GPS_RX_PIN=20, GPS_TX_PIN=21)
 *  - Active-Low Buzzer on GPIO 4 (BUZZER_ON=LOW, BUZZER_OFF=HIGH)
 *  - Wi-Fi STA (8.5 dBm TX power cap) + Non-blocking Blynk IoT (V0-V7 & fall_alert)
 */

#define BLYNK_TEMPLATE_ID   "TMPL3De8Ru_hz"
#define BLYNK_TEMPLATE_NAME "smart shoe"
#define BLYNK_AUTH_TOKEN    "p7apYSWFimYyqWpvLOpKtAjP_0-kS0bx"
#define BLYNK_PRINT Serial

#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <WiFi.h>
#include <WiFiClient.h>
#include <BlynkSimpleEsp32.h>
#include <TinyGPSPlus.h>
#include "decision_tree_classifier.h"

// 2.4 GHz Wi-Fi Credentials
char ssid[] = "SMARTSHOE";
char pass[] = "SMARTSHOE";

// ================ ESP32-C3 SUPER MINI HARDWARE PIN CONFIGURATION ============
// Anatomical Plantar FSRs on ADC1 Pins
#define PIN_FSR_HEEL       0   // Blynk V0, buf_heel
#define PIN_FSR_MID        1   // Blynk V1, buf_mid
#define PIN_FSR_TOE        2   // Blynk V2, buf_toe
#define PIN_FSR_FORE       3   // Blynk V3, buf_fore

// Ordered Heel, Mid, Fore, Toe so fsrCal[0..3] & fsrTare[0..3] match OIN-10 buffers
const int FSR_PINS[4] = {PIN_FSR_HEEL, PIN_FSR_MID, PIN_FSR_FORE, PIN_FSR_TOE};
const int NUM_FSRS    = 4;

// MPU6050 / MPU6500 (I2C @ 100 kHz)
#define I2C_SDA            6
#define I2C_SCL            7
#define I2C_FREQ_HZ        100000
#define MPU_ADDR           0x68

// NEO-6M GPS Module (UART1 @ 9600 baud)
#define GPS_RX_PIN         20  // ESP32-C3 RX <- GPS TX
#define GPS_TX_PIN         21  // ESP32-C3 TX -> GPS RX

// Active-Low Buzzer
#define BUZZER_PIN         4
#define BUZZER_ON          LOW
#define BUZZER_OFF         HIGH

// ======================== SAMPLING & OIN-10 CONFIG ==========================
#define SAMPLE_RATE_HZ            50
#define SAMPLE_INTERVAL_US        (1000000UL / SAMPLE_RATE_HZ) // 20,000 us (20 ms)
#define WINDOW_SIZE               50                           // 50 samples = 1.0 s
#define STEP_SIZE                 25                           // 50% overlap (every 500 ms)

#define IMPACT_SETTLE_MS          1000UL  // 1.0 s mechanical settling after trigger
#define STILLNESS_CONFIRMATION_MS 1500UL  // 1.5 s post-impact immobility window
#define STILLNESS_SVM_STD_MAX     1.2f    // m/s^2
#define STILLNESS_GM_MAX          1.0f    // rad/s
#define HARD_SVM_THRESH_MPS2      20.0f   // Dual-path hard impact acceleration gate
#define HARD_JERK_THRESH_MPS3     200.0f  // Dual-path hard impact jerk gate
#define SOFT_SVM_THRESH_MPS2      14.0f   // Dual-path soft/damped fall gate
#define HIGH_PRESSURE_RAW_THRESH  3200    // 12-bit threshold for V5 status

#define GRAVITY_EARTH             9.80665f
#define DEG_TO_RAD_F              (3.1415926535f / 180.0f)

// ======================== GLOBAL BUFFERS & STATE ============================
// Circular sample buffers (all indexed 0 .. WINDOW_SIZE-1)
float buf_ax[WINDOW_SIZE];
float buf_ay[WINDOW_SIZE];
float buf_az[WINDOW_SIZE];
float buf_gx[WINDOW_SIZE];
float buf_gy[WINDOW_SIZE];
float buf_gz[WINDOW_SIZE];
float buf_heel[WINDOW_SIZE];
float buf_mid[WINDOW_SIZE];
float buf_fore[WINDOW_SIZE];
float buf_toe[WINDOW_SIZE];

int writeIndex = 0;
unsigned long samplesCollected = 0;
unsigned long lastSampleUs = 0;

// 12-bit FSR raw readings, zero-tare offsets, and quiet-standing baseline
int   fsrRaw[4]  = {0, 0, 0, 0};
float fsrTare[4] = {0.0f, 0.0f, 0.0f, 0.0f};
// Scaled 4x from 10-bit (1000.0f) to match 12-bit (0-4095) ADC resolution
float standing_total_baseline = 4000.0f;

// Instantaneous G-force & peak impact G
float currentGForce = 1.0f;
float lastImpactG   = 0.0f;

// Causal 2-of-3 temporal confirmation history
int windowHistory[3] = {0, 0, 0};

// State Machine
enum SystemState {
    STATE_MONITORING,
    STATE_IMPACT_DETECTED,
    STATE_CONFIRMING_STILLNESS,
    STATE_ALARM_DISPATCHED
};

SystemState currentState = STATE_MONITORING;
unsigned long stateTimerStart = 0;

// Non-blocking 3x 300 ms fall buzzer pattern state
bool beepActive = false;
int beepCountRemaining = 0;
bool beepPhaseOn = false;
unsigned long beepPhaseStartMs = 0;
const unsigned long BEEP_DURATION_MS = 300UL;
bool manualBuzzerActive = false;
bool buzzerMuted = false;

// Blynk & GPS Globals
HardwareSerial gpsSerial(1);
TinyGPSPlus gps;
BlynkTimer timer;

String lastMapsLink = "Acquiring GPS Fix...";
const unsigned long ALERT_COOLDOWN_MS = 15000UL;
unsigned long lastAlertSentMs = 0;

// ======================== BUZZER & TELEMETRY HELPERS ========================
void startFallBeepPattern() {
    if (buzzerMuted) {
        beepActive = false;
        beepCountRemaining = 0;
        digitalWrite(BUZZER_PIN, BUZZER_OFF);
        return;
    }
    beepActive = true;
    beepCountRemaining = 3;
    beepPhaseOn = true;
    beepPhaseStartMs = millis();
    digitalWrite(BUZZER_PIN, BUZZER_ON);
}

void updateFallBeeps() {
    if (!beepActive) {
        return;
    }

    if (buzzerMuted) {
        beepActive = false;
        beepCountRemaining = 0;
        digitalWrite(BUZZER_PIN, BUZZER_OFF);
        return;
    }

    unsigned long nowMs = millis();
    if (nowMs - beepPhaseStartMs >= BEEP_DURATION_MS) {
        beepPhaseStartMs = nowMs;
        if (beepPhaseOn) {
            digitalWrite(BUZZER_PIN, manualBuzzerActive ? BUZZER_ON : BUZZER_OFF);
            beepPhaseOn = false;
            beepCountRemaining--;
            if (beepCountRemaining <= 0) {
                beepActive = false;
            }
        } else {
            digitalWrite(BUZZER_PIN, BUZZER_ON);
            beepPhaseOn = true;
        }
    }
}

const char* getSystemStatusString() {
    switch (currentState) {
        case STATE_ALARM_DISPATCHED:
            return "FALL DETECTED!";
        case STATE_IMPACT_DETECTED:
        case STATE_CONFIRMING_STILLNESS:
            return "Impact - Verifying";
        case STATE_MONITORING:
        default:
            for (int i = 0; i < NUM_FSRS; i++) {
                if (fsrRaw[i] > HIGH_PRESSURE_RAW_THRESH) {
                    return "High Foot Pressure";
                }
            }
            return "Normal";
    }
}

void sendTelemetry() {
    if (!Blynk.connected()) {
        return;
    }

    // Physical GPIO mapping: V0=Heel(GPIO0), V1=Mid(GPIO1), V2=Toe(GPIO2), V3=Fore(GPIO3)
    Blynk.virtualWrite(V0, fsrRaw[0]); // PIN_FSR_HEEL
    Blynk.virtualWrite(V1, fsrRaw[1]); // PIN_FSR_MID
    Blynk.virtualWrite(V2, fsrRaw[3]); // PIN_FSR_TOE
    Blynk.virtualWrite(V3, fsrRaw[2]); // PIN_FSR_FORE
    Blynk.virtualWrite(V4, currentGForce);
    Blynk.virtualWrite(V5, getSystemStatusString());
    Blynk.virtualWrite(V6, lastMapsLink);
}

void dispatchBlynkFallAlert() {
    unsigned long nowMs = millis();
    if (lastAlertSentMs == 0 || (nowMs - lastAlertSentMs >= ALERT_COOLDOWN_MS)) {
        if (Blynk.connected()) {
            String alertBody = "Fall detected! Peak G-Force: " + String(lastImpactG, 1) +
                               "G | Location: " + lastMapsLink;
            Blynk.logEvent("fall_alert", alertBody);
            Blynk.virtualWrite(V5, getSystemStatusString());
            Blynk.virtualWrite(V6, lastMapsLink);
            lastAlertSentMs = nowMs;
            Serial.println("[BLYNK] fall_alert dispatched: " + alertBody);
        } else {
            Serial.println("[BLYNK] Fall confirmed while Wi-Fi/Blynk offline (local buzzer sounded).");
        }
    }
}

BLYNK_CONNECTED() {
    Blynk.syncVirtual(V7);
}

BLYNK_WRITE(V7) {
    int val = param.asInt();

    if (val == 0) {
        manualBuzzerActive = false;
        // Mute active fall beeps if triggered mid-event; keep unmuted in normal monitoring
        buzzerMuted = (currentState != STATE_MONITORING);
        beepActive = false;
        beepCountRemaining = 0;
        digitalWrite(BUZZER_PIN, BUZZER_OFF);

        if (currentState == STATE_ALARM_DISPATCHED) {
            currentState = STATE_MONITORING;
            windowHistory[0] = 0;
            windowHistory[1] = 0;
            windowHistory[2] = 0;
            buzzerMuted = false;
            Serial.println("[BLYNK] V7 OFF: Reset STATE_ALARM_DISPATCHED -> STATE_MONITORING.");
            if (Blynk.connected()) {
                Blynk.virtualWrite(V5, getSystemStatusString());
            }
        } else {
            Serial.printf("[BLYNK] V7 OFF: Manual buzzer disabled (buzzerMuted=%s).\n",
                          buzzerMuted ? "true" : "false");
        }
    } else {
        manualBuzzerActive = true;
        buzzerMuted = false;
        digitalWrite(BUZZER_PIN, BUZZER_ON);
        Serial.println("[BLYNK] V7 ON: Manual buzzer enabled (active-low).");
    }
}

// ======================== SENSOR DRIVERS ====================================
void writeMPURegister(uint8_t reg, uint8_t val) {
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(reg);
    Wire.write(val);
    Wire.endTransmission(true);
}

bool initMPU() {
    Wire.begin(I2C_SDA, I2C_SCL, I2C_FREQ_HZ);

    // Check WHO_AM_I (0x68 = MPU6050, 0x70 = MPU6500)
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(0x75);
    Wire.endTransmission(false);
    Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)1, (uint8_t)true);
    uint8_t whoAmI = Wire.available() ? Wire.read() : 0x00;

    if (whoAmI != 0x68 && whoAmI != 0x70) {
        Serial.printf("[IMU] ERROR: MPU not detected on 0x68! (WHO_AM_I = 0x%02X)\n", whoAmI);
        return false;
    }

    Serial.printf("[IMU] WHO_AM_I = 0x%02X (%s)\n",
                  whoAmI, (whoAmI == 0x70) ? "MPU6500" : "MPU6050");

    writeMPURegister(0x6B, 0x00); // PWR_MGMT_1: Wake up
    writeMPURegister(0x1C, 0x18); // ACCEL_CONFIG: +/- 16g (2048 LSB/g)
    writeMPURegister(0x1B, 0x18); // GYRO_CONFIG: +/- 2000 dps (16.4 LSB/dps)
    writeMPURegister(0x1A, 0x03); // CONFIG: DLPF_CFG = 3 (~42 Hz)

    Serial.println("[IMU] Configured: +/-16g, +/-2000dps, 42Hz DLPF @ 100kHz I2C.");
    return true;
}

void readMPURaw(float &ax, float &ay, float &az, float &gx, float &gy, float &gz) {
    ax = 0.0f;
    ay = 0.0f;
    az = GRAVITY_EARTH;
    gx = 0.0f;
    gy = 0.0f;
    gz = 0.0f;

    Wire.beginTransmission(MPU_ADDR);
    Wire.write(0x3B);
    Wire.endTransmission(false);
    Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)14, (uint8_t)true);

    if (Wire.available() >= 14) {
        uint8_t axH = Wire.read(), axL = Wire.read();
        uint8_t ayH = Wire.read(), ayL = Wire.read();
        uint8_t azH = Wire.read(), azL = Wire.read();
        Wire.read(); Wire.read(); // Skip temperature registers
        uint8_t gxH = Wire.read(), gxL = Wire.read();
        uint8_t gyH = Wire.read(), gyL = Wire.read();
        uint8_t gzH = Wire.read(), gzL = Wire.read();

        int16_t raw_ax = (int16_t)((axH << 8) | axL);
        int16_t raw_ay = (int16_t)((ayH << 8) | ayL);
        int16_t raw_az = (int16_t)((azH << 8) | azL);
        int16_t raw_gx = (int16_t)((gxH << 8) | gxL);
        int16_t raw_gy = (int16_t)((gyH << 8) | gyL);
        int16_t raw_gz = (int16_t)((gzH << 8) | gzL);

        ax = ((float)raw_ax / 2048.0f) * GRAVITY_EARTH;
        ay = ((float)raw_ay / 2048.0f) * GRAVITY_EARTH;
        az = ((float)raw_az / 2048.0f) * GRAVITY_EARTH;

        gx = ((float)raw_gx / 16.4f) * DEG_TO_RAD_F;
        gy = ((float)raw_gy / 16.4f) * DEG_TO_RAD_F;
        gz = ((float)raw_gz / 16.4f) * DEG_TO_RAD_F;
    }
}

void calibrateZeroTare() {
    Serial.println("[CAL] Calibrating power-on zero-tare... Keep shoe UNLOADED.");
    long sums[NUM_FSRS] = {0, 0, 0, 0};
    const int CAL_SAMPLES = 100;

    for (int s = 0; s < CAL_SAMPLES; s++) {
        for (int i = 0; i < NUM_FSRS; i++) {
            sums[i] += analogRead(FSR_PINS[i]);
        }
        delay(10); // Setup-only calibration pause (~1.0 s total)
    }

    for (int i = 0; i < NUM_FSRS; i++) {
        fsrTare[i] = (float)sums[i] / CAL_SAMPLES;
    }

    Serial.printf("[CAL] Zero-Tare Offsets (12-bit): Heel(GPIO0)=%.1f, Mid(GPIO1)=%.1f, Fore(GPIO3)=%.1f, Toe(GPIO2)=%.1f\n",
                  fsrTare[0], fsrTare[1], fsrTare[2], fsrTare[3]);
}

// ======================== OIN-10 FEATURE EXTRACTION =========================
OINFeatures extractWindowFeatures(float &currentTotalPressure) {
    OINFeatures f;
    float svm_vals[WINDOW_SIZE];

    float svm_sum = 0.0f;
    float svm_min = 1e6f;
    float svm_max = -1e6f;
    float gm_min  = 1e6f;
    float gm_max  = -1e6f;
    float p_norm_min = 1e6f;
    float p_norm_max = -1e6f;
    float heel_ratio_sum = 0.0f;
    float last_p_total = 0.0f;

    for (int i = 0; i < WINDOW_SIZE; i++) {
        int idx = (writeIndex + i) % WINDOW_SIZE;

        float ax = buf_ax[idx];
        float ay = buf_ay[idx];
        float az = buf_az[idx];
        float gx = buf_gx[idx];
        float gy = buf_gy[idx];
        float gz = buf_gz[idx];

        float h  = buf_heel[idx];
        float m  = buf_mid[idx];
        float fo = buf_fore[idx];
        float t  = buf_toe[idx];

        float svm = sqrtf(ax * ax + ay * ay + az * az);
        float gm  = sqrtf(gx * gx + gy * gy + gz * gz);
        svm_vals[i] = svm;

        svm_sum += svm;
        if (svm < svm_min) svm_min = svm;
        if (svm > svm_max) svm_max = svm;
        if (gm  < gm_min)  gm_min  = gm;
        if (gm  > gm_max)  gm_max  = gm;

        float p_total = h + m + fo + t;
        last_p_total = p_total;
        float p_safe = (p_total > 0.001f) ? p_total : 0.001f;
        float p_norm = p_total / standing_total_baseline;

        if (p_norm < p_norm_min) p_norm_min = p_norm;
        if (p_norm > p_norm_max) p_norm_max = p_norm;

        heel_ratio_sum += (h / p_safe);
    }

    currentTotalPressure = last_p_total;

    // SVM standard deviation across the window
    float svm_mean = svm_sum / WINDOW_SIZE;
    float var_sum = 0.0f;
    for (int i = 0; i < WINDOW_SIZE; i++) {
        float diff = svm_vals[i] - svm_mean;
        var_sum += diff * diff;
    }
    float svm_std = sqrtf(var_sum / WINDOW_SIZE);

    // Peak dynamic jerk (d(SVM)/dt) across consecutive samples
    float max_jerk = 0.0f;
    const float dt = 1.0f / SAMPLE_RATE_HZ; // 0.02 s
    for (int i = 1; i < WINDOW_SIZE; i++) {
        float jerk = fabsf(svm_vals[i] - svm_vals[i - 1]) / dt;
        if (jerk > max_jerk) max_jerk = jerk;
    }

    f.GM_max            = gm_max;
    f.SVM_max           = svm_max;
    f.SVM_min           = svm_min;
    f.SVM_range         = svm_max - svm_min;
    f.SVM_std           = svm_std;
    f.GM_range          = gm_max - gm_min;
    f.Jerk_max          = max_jerk;
    f.P_total_min_ratio = p_norm_min;
    f.P_drop_range      = p_norm_max - p_norm_min;
    f.Heel_ratio_mean   = heel_ratio_sum / WINDOW_SIZE;

    return f;
}

// ======================== SETUP & NON-BLOCKING LOOP =========================
void setup() {
    Serial.begin(115200);
    delay(300);
    Serial.println("\n=== SMART SHOE ESP32-C3 OIN-10 + BLYNK + GPS FIRMWARE ===");

    pinMode(BUZZER_PIN, OUTPUT);
    digitalWrite(BUZZER_PIN, BUZZER_OFF);

    analogReadResolution(12); // 12-bit ADC (0 - 4095)

    if (!initMPU()) {
        Serial.println("[SYS] WARNING: IMU initialization failed; check I2C wiring (SDA=6, SCL=7).");
    }
    calibrateZeroTare();

    gpsSerial.begin(9600, SERIAL_8N1, GPS_RX_PIN, GPS_TX_PIN);
    Serial.printf("[GPS] HardwareSerial(1) started @ 9600 baud (RX=%d, TX=%d).\n",
                  GPS_RX_PIN, GPS_TX_PIN);

    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid, pass);
    WiFi.setTxPower(WIFI_POWER_8_5dBm);
    Blynk.config(BLYNK_AUTH_TOKEN);
    timer.setInterval(1000L, sendTelemetry);
    Serial.println("[NET] Wi-Fi (STA, 8.5 dBm) & non-blocking Blynk configured.");

    lastSampleUs = micros();
    Serial.println("[SYS] 50 Hz micros() sampling armed. System in Normal Monitoring.");
}

void loop() {
    // 1. Non-blocking NEO-6M GPS UART drain
    int gpsBytes = 0;
    while (gpsSerial.available() > 0 && gpsBytes < 64) {
        if (gps.encode(gpsSerial.read())) {
            if (gps.location.isValid() && gps.location.isUpdated()) {
                lastMapsLink = "https://maps.google.com/?q=" +
                               String(gps.location.lat(), 6) + "," +
                               String(gps.location.lng(), 6);
            }
        }
        gpsBytes++;
    }

    // 2. Non-blocking 3x 300 ms fall buzzer pattern service
    updateFallBeeps();

    // 3. Deterministic 50 Hz (20,000 us) sampling & OIN-10 inference loop
    unsigned long nowUs = micros();
    if ((unsigned long)(nowUs - lastSampleUs) >= SAMPLE_INTERVAL_US) {
        lastSampleUs += SAMPLE_INTERVAL_US;
        if ((unsigned long)(nowUs - lastSampleUs) >= SAMPLE_INTERVAL_US) {
            lastSampleUs = nowUs; // Resync if delayed by more than one full period
        }

        float ax, ay, az, gx, gy, gz;
        readMPURaw(ax, ay, az, gx, gy, gz);

        float svmNow = sqrtf(ax * ax + ay * ay + az * az);
        currentGForce = svmNow / GRAVITY_EARTH;

        // Read raw 12-bit FSRs (V0-V3) and compute tare-subtracted counts for OIN-10
        float fsrCal[NUM_FSRS];
        for (int i = 0; i < NUM_FSRS; i++) {
            fsrRaw[i] = analogRead(FSR_PINS[i]);
            float diff = (float)fsrRaw[i] - fsrTare[i];
            fsrCal[i] = (diff > 0.0f) ? diff : 0.0f;
        }

        // Write to circular buffers
        buf_ax[writeIndex]   = ax;
        buf_ay[writeIndex]   = ay;
        buf_az[writeIndex]   = az;
        buf_gx[writeIndex]   = gx;
        buf_gy[writeIndex]   = gy;
        buf_gz[writeIndex]   = gz;
        buf_heel[writeIndex] = fsrCal[0];
        buf_mid[writeIndex]  = fsrCal[1];
        buf_fore[writeIndex] = fsrCal[2];
        buf_toe[writeIndex]  = fsrCal[3];

        writeIndex = (writeIndex + 1) % WINDOW_SIZE;
        samplesCollected++;

        // Sliding window inference every STEP_SIZE samples (25 = 50% overlap)
        if (samplesCollected >= WINDOW_SIZE && (samplesCollected % STEP_SIZE == 0)) {
            float currentPressure = 0.0f;
            OINFeatures features = extractWindowFeatures(currentPressure);

            int rawPrediction = classify_oin_window(features);

            // Causal 2-of-3 Temporal Confirmation
            windowHistory[0] = windowHistory[1];
            windowHistory[1] = windowHistory[2];
            windowHistory[2] = rawPrediction;
            int confirmedCount = windowHistory[0] + windowHistory[1] + windowHistory[2];
            bool temporalTrigger = (confirmedCount >= 2);

            // Dual-Path Triggering: Hard impact vs. Soft/Damped fall
            bool hardFallTrigger = temporalTrigger &&
                                   (features.SVM_max > HARD_SVM_THRESH_MPS2 ||
                                    features.Jerk_max > HARD_JERK_THRESH_MPS3);

            bool softFallTrigger = (features.SVM_max > SOFT_SVM_THRESH_MPS2) &&
                                   (features.P_total_min_ratio < 0.20f) &&
                                   (features.P_drop_range > 0.40f);

            switch (currentState) {
                case STATE_MONITORING:
                    if (hardFallTrigger || softFallTrigger) {
                        lastImpactG = features.SVM_max / GRAVITY_EARTH;
                        Serial.println(hardFallTrigger ? "[ALERT] Hard Impact Triggered -> Verifying..."
                                                       : "[ALERT] Soft/Damped Fall Triggered -> Verifying...");
                        currentState = STATE_IMPACT_DETECTED;
                        stateTimerStart = millis();
                    }
                    break;

                case STATE_IMPACT_DETECTED:
                    if ((features.SVM_max / GRAVITY_EARTH) > lastImpactG) {
                        lastImpactG = features.SVM_max / GRAVITY_EARTH;
                    }
                    if (millis() - stateTimerStart >= IMPACT_SETTLE_MS) {
                        currentState = STATE_CONFIRMING_STILLNESS;
                        stateTimerStart = millis();
                    }
                    break;

                case STATE_CONFIRMING_STILLNESS:
                    if (features.SVM_std < STILLNESS_SVM_STD_MAX &&
                        features.GM_max < STILLNESS_GM_MAX &&
                        currentPressure < (standing_total_baseline * 0.35f))
                    {
                        if (millis() - stateTimerStart >= STILLNESS_CONFIRMATION_MS) {
                            Serial.println("[CONFIRMED] Fall verified (1.5s stillness + unloading)!");
                            currentState = STATE_ALARM_DISPATCHED;
                            stateTimerStart = millis();
                            startFallBeepPattern();
                            dispatchBlynkFallAlert();
                        }
                    } else {
                        Serial.println("[REJECTED] Motion/weight-bearing resumed. Returning to Normal.");
                        currentState = STATE_MONITORING;
                        buzzerMuted = false;
                    }
                    break;

                case STATE_ALARM_DISPATCHED:
                    if (currentPressure > (standing_total_baseline * 0.50f)) {
                        if (millis() - stateTimerStart >= ALERT_COOLDOWN_MS) {
                            Serial.println("[RECOVERED] Weight-bearing resumed. Auto-rearming -> STATE_MONITORING.");
                            currentState = STATE_MONITORING;
                            windowHistory[0] = 0;
                            windowHistory[1] = 0;
                            windowHistory[2] = 0;
                            buzzerMuted = false;
                        }
                    } else {
                        // Only re-dispatch while unloaded (<= 50% standing baseline)
                        dispatchBlynkFallAlert();
                    }
                    break;
            }
        }
    }

    // 4. Non-blocking Blynk & Telemetry service
    if (WiFi.status() == WL_CONNECTED) {
        Blynk.run();
    }
    timer.run();
}
