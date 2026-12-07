/**
 * Final Year Project: Smart Insole Fall Detection System
 * Embedded Firmware for ESP32-C3 Super Mini Microcontroller (v2.1 - Blynk IoT + NEO-6M GPS)
 * 
 * Features & Optimizations:
 *  1. 50 Hz Hardware Timer Interrupt (20,000 us sampling interval).
 *  2. 4-Channel Plantar FSR sensing (ADC1 GPIOs 3, 0, 2, 1) with power-on zero-tare subtraction.
 *  3. MPU6050 / MPU6500 6-DOF IMU reading via I2C Fast-Mode (400 kHz, SDA=6, SCL=7).
 *  4. Orientation-Invariant 3D Vector Norms (SVM, GM, Vector Jerk).
 *  5. Real-time Decision Tree inference (< 50 us latency) via decision_tree_classifier.h.
 *  6. Causal 2-of-3 Temporal Confirmation Filter.
 *  7. Dual-Path Triggering: Captures both High-Shock Falls & Soft/Damped Falls (F07/F10).
 *  8. Configurable Post-Impact Stillness Window (1.0 s - 3.0 s) via user presets.
 *  9. Multi-Modal Plantar Pressure Fusion (Non-weight-bearing floor confirmation).
 * 10. Non-blocking Blynk IoT Cloud telemetry (V0-V6), push event ("fall_alert"),
 *     NEO-6M GPS Google Maps tracking, local buzzer, and V7 remote cancel/buzzer control.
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

// ======================== OPERATIONAL USER PRESETS =========================
// Select User Profile Preset:
//   1 = HIGH_SENSITIVITY (Sedentary / High-risk elderly: captures slow/damped falls)
//   2 = BALANCED_DEFAULT (Recommended: optimal false-alarm rejection with 1.5s stillness)
//   3 = ACTIVE_LIFESTYLE (Active users / runners: 2.5s stillness, strict shock gating)
#define USER_PROFILE_PRESET 2

#if USER_PROFILE_PRESET == 1
    #define STILLNESS_CONFIRMATION_MS 1000  // 1.0 s verification window
    #define IMPACT_SHOCK_THRESH_MPS2  16.0f // Lower shock gate (1.63 g) for damped falls
    #define STILLNESS_SVM_STD_MAX     1.5f  // Permissive stillness threshold
#elif USER_PROFILE_PRESET == 3
    #define STILLNESS_CONFIRMATION_MS 2500  // 2.5 s verification window
    #define IMPACT_SHOCK_THRESH_MPS2  25.0f // High shock gate (2.55 g) for active users
    #define STILLNESS_SVM_STD_MAX     1.0f  // Strict stillness threshold
#else // BALANCED_DEFAULT (Preset 2)
    #define STILLNESS_CONFIRMATION_MS 1500  // 1.5 s verification window
    #define IMPACT_SHOCK_THRESH_MPS2  20.0f // Standard impact gate (2.04 g)
    #define STILLNESS_SVM_STD_MAX     1.2f  // Standard stillness threshold
#endif

// ================ ESP32-C3 SUPER MINI HARDWARE PIN CONFIGURATION ============
// Plantar FSRs (ADC1 Pins — Wi-Fi safe, ordered Heel-to-Toe)
#define PIN_FSR_HEEL       3   // ADC1_CH3
#define PIN_FSR_MID_1      0   // ADC1_CH0 (Midfoot 1)
#define PIN_FSR_MID_2      2   // ADC1_CH2 (Midfoot 2)
#define PIN_FSR_TOE        1   // ADC1_CH1

// MPU6050 / MPU6500 (I2C Fast-Mode 400 kHz)
#define I2C_SDA            6
#define I2C_SCL            7
#define MPU_ADDR           0x68

// NEO-6M GPS Module (UART1 @ 9600 baud)
#define GPS_RX_PIN         20  // ESP32-C3 RX <- GPS TX
#define GPS_TX_PIN         21  // ESP32-C3 TX -> GPS RX

// Buzzer (Active-Low: LOW = ON, HIGH = OFF)
#define PIN_BUZZER         4
#define BUZZER_ON          LOW
#define BUZZER_OFF         HIGH

// ======================== SAMPLING & TIMING CONFIG ==========================
#define SAMPLE_RATE_HZ     50
#define SAMPLE_INTERVAL_US (1000000 / SAMPLE_RATE_HZ) // 20,000 us = 20 ms
#define WINDOW_SIZE        50                         // 50 samples = 1.0 second
#define STEP_SIZE          25                         // 50% overlap (every 500 ms)

#define GRAVITY_EARTH      9.80665f
#define DEG_TO_RAD_F       (3.1415926535f / 180.0f)

// ======================== GLOBAL BUFFERS & STATE ============================
hw_timer_t * sampleTimer = NULL;
volatile bool sampleReadyFlag = false;

// Circular sample buffers
float buf_ax[WINDOW_SIZE];
float buf_ay[WINDOW_SIZE];
float buf_az[WINDOW_SIZE];
float buf_gx[WINDOW_SIZE];
float buf_gy[WINDOW_SIZE];
float buf_gz[WINDOW_SIZE];
float buf_heel[WINDOW_SIZE];
float buf_mid1[WINDOW_SIZE];
float buf_mid2[WINDOW_SIZE];
float buf_toe[WINDOW_SIZE];

volatile int writeIndex = 0;
volatile int samplesCollected = 0;

// Tare and baseline values
float tare_heel = 0.0f;
float tare_mid1 = 0.0f;
float tare_mid2 = 0.0f;
float tare_toe  = 0.0f;
float standing_total_baseline = 1000.0f; // Calibrated during quiet standing

// Live telemetry values (tare-subtracted FSRs & instantaneous G-force)
float latest_fsr_heel = 0.0f;
float latest_fsr_mid1 = 0.0f;
float latest_fsr_mid2 = 0.0f;
float latest_fsr_toe  = 0.0f;
float currentGForce   = 1.0f;
float lastImpactG     = 0.0f;

// Temporal confirmation history (last 3 window decisions)
int windowHistory[3] = {0, 0, 0};

// State Machine
enum SystemState {
    STATE_MONITORING,
    STATE_IMPACT_DETECTED,
    STATE_CONFIRMING_STILLNESS,
    STATE_ALERT_COUNTDOWN,
    STATE_ALARM_DISPATCHED
};

SystemState currentState = STATE_MONITORING;
unsigned long stateTimerStart = 0;
const unsigned long COUNTDOWN_DURATION_MS = 30000; // 30-second cancellation window

// Blynk & GPS Globals
HardwareSerial gpsSerial(1);
TinyGPSPlus gps;
BlynkTimer timer;

String lastMapsLink = "Acquiring GPS Fix...";
const unsigned long ALERT_COOLDOWN_MS = 15000; // 15-second Blynk event cooldown
unsigned long lastAlertSentMs = 0;
bool manualBuzzerActive = false;

// ======================== HARDWARE TIMER ISR ================================
void IRAM_ATTR onSampleTimer() {
    sampleReadyFlag = true;
}

// ======================== STATUS & BLYNK HELPERS ============================
const char* getSystemStatusString() {
    switch (currentState) {
        case STATE_MONITORING:           return "Monitoring";
        case STATE_IMPACT_DETECTED:      return "Impact Detected";
        case STATE_CONFIRMING_STILLNESS: return "Confirming Stillness";
        case STATE_ALERT_COUNTDOWN:      return "ALERT COUNTDOWN";
        case STATE_ALARM_DISPATCHED:     return "FALL CONFIRMED!";
        default:                         return "Monitoring";
    }
}

void sendTelemetry() {
    if (!Blynk.connected()) {
        return;
    }

    Blynk.virtualWrite(V0, latest_fsr_toe);
    Blynk.virtualWrite(V1, latest_fsr_mid1);
    Blynk.virtualWrite(V2, latest_fsr_mid2);
    Blynk.virtualWrite(V3, latest_fsr_heel);
    Blynk.virtualWrite(V4, currentGForce);
    Blynk.virtualWrite(V5, getSystemStatusString());
    Blynk.virtualWrite(V6, lastMapsLink);
}

void dispatchBlynkFallAlert() {
    if (lastAlertSentMs == 0 || (millis() - lastAlertSentMs >= ALERT_COOLDOWN_MS)) {
        if (Blynk.connected()) {
            String alertBody = "Fall detected! G-Force: " + String(lastImpactG, 1) + "G | Location: " + lastMapsLink;
            Blynk.logEvent("fall_alert", alertBody);
            Blynk.virtualWrite(V5, getSystemStatusString());
            Blynk.virtualWrite(V6, lastMapsLink);
            lastAlertSentMs = millis();
            Serial.println("[BLYNK] Fall alert dispatched: " + alertBody);
        }
    }
}

BLYNK_WRITE(V7) {
    int val = param.asInt();

    if (currentState == STATE_ALERT_COUNTDOWN || currentState == STATE_ALARM_DISPATCHED) {
        // Remote cancel/reset active countdown or alarm
        manualBuzzerActive = false;
        digitalWrite(PIN_BUZZER, BUZZER_OFF);
        currentState = STATE_MONITORING;
        windowHistory[0] = windowHistory[1] = windowHistory[2] = 0;
        Serial.println("[BLYNK] Alarm cancelled/reset via V7. Returning to Monitoring.");

        if (Blynk.connected()) {
            Blynk.virtualWrite(V5, getSystemStatusString());
            if (val != 0) {
                Blynk.virtualWrite(V7, 0);
            }
        }
    } else {
        // Manual buzzer control during monitoring
        manualBuzzerActive = (val == 1);
        digitalWrite(PIN_BUZZER, manualBuzzerActive ? BUZZER_ON : BUZZER_OFF);
        Serial.printf("[BLYNK] Manual buzzer %s via V7.\n", manualBuzzerActive ? "ON" : "OFF");
    }
}

// ======================== SENSOR DRIVERS ====================================
void initMPU6500() {
    Wire.begin(I2C_SDA, I2C_SCL, 400000); // 400 kHz Fast-Mode I2C

    // Wake up MPU
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(0x6B); // PWR_MGMT_1 register
    Wire.write(0x00); // Wake up
    Wire.endTransmission(true);

    // Set Accelerometer to +/- 16g range
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(0x1C); // ACCEL_CONFIG
    Wire.write(0x18); // +/- 16g
    Wire.endTransmission(true);

    // Set Gyroscope to +/- 2000 deg/s range
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(0x1B); // GYRO_CONFIG
    Wire.write(0x18); // +/- 2000 deg/s
    Wire.endTransmission(true);

    // Set Digital Low Pass Filter to ~42 Hz cutoff
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(0x1A); // CONFIG
    Wire.write(0x03); // DLPF_CFG = 3 (42 Hz)
    Wire.endTransmission(true);

    Serial.println("[IMU] MPU6050/MPU6500 initialized: +/-16g, +/-2000dps, 42Hz DLPF.");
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
        int16_t raw_ax = Wire.read() << 8 | Wire.read();
        int16_t raw_ay = Wire.read() << 8 | Wire.read();
        int16_t raw_az = Wire.read() << 8 | Wire.read();
        Wire.read(); Wire.read(); // Skip temp
        int16_t raw_gx = Wire.read() << 8 | Wire.read();
        int16_t raw_gy = Wire.read() << 8 | Wire.read();
        int16_t raw_gz = Wire.read() << 8 | Wire.read();

        // Convert raw counts to SI units
        ax = (raw_ax / 2048.0f) * GRAVITY_EARTH;
        ay = (raw_ay / 2048.0f) * GRAVITY_EARTH;
        az = (raw_az / 2048.0f) * GRAVITY_EARTH;

        gx = (raw_gx / 16.4f) * DEG_TO_RAD_F;
        gy = (raw_gy / 16.4f) * DEG_TO_RAD_F;
        gz = (raw_gz / 16.4f) * DEG_TO_RAD_F;
    }
}

void calibrateZeroTare() {
    Serial.println("[CAL] Calibrating zero-tare... Ensure shoe insole is UNLOADED.");
    long sum_h = 0, sum_m1 = 0, sum_m2 = 0, sum_t = 0;
    const int CAL_SAMPLES = 100;

    for (int i = 0; i < CAL_SAMPLES; i++) {
        sum_h  += analogRead(PIN_FSR_HEEL);
        sum_m1 += analogRead(PIN_FSR_MID_1);
        sum_m2 += analogRead(PIN_FSR_MID_2);
        sum_t  += analogRead(PIN_FSR_TOE);
        delay(10);
    }

    tare_heel = (float)sum_h  / CAL_SAMPLES;
    tare_mid1 = (float)sum_m1 / CAL_SAMPLES;
    tare_mid2 = (float)sum_m2 / CAL_SAMPLES;
    tare_toe  = (float)sum_t  / CAL_SAMPLES;

    Serial.printf("[CAL] Tare Offsets: Heel=%.1f, Mid1=%.1f, Mid2=%.1f, Toe=%.1f\n",
                  tare_heel, tare_mid1, tare_mid2, tare_toe);
}

// ======================== FEATURE EXTRACTION ================================
OINFeatures extractWindowFeatures(float &currentTotalPressure) {
    OINFeatures f;
    float svm_vals[WINDOW_SIZE];
    float gm_vals[WINDOW_SIZE];
    float p_norm_vals[WINDOW_SIZE];
    float heel_ratios[WINDOW_SIZE];

    float svm_sum = 0.0f;
    float gm_sum = 0.0f;
    float svm_min = 1e6f;
    float svm_max = -1e6f;
    float gm_min = 1e6f;
    float gm_max = -1e6f;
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

        // Map Heel, Midfoot 1, Midfoot 2, Toe so p_total & heel_ratio remain exact
        float h  = buf_heel[idx];
        float m  = buf_mid1[idx];
        float fo = buf_mid2[idx];
        float t  = buf_toe[idx];

        // 3D Vector Norms
        float svm = sqrtf(ax * ax + ay * ay + az * az);
        float gm  = sqrtf(gx * gx + gy * gy + gz * gz);
        svm_vals[i] = svm;
        gm_vals[i]  = gm;

        svm_sum += svm;
        gm_sum  += gm;
        if (svm < svm_min) svm_min = svm;
        if (svm > svm_max) svm_max = svm;
        if (gm  < gm_min)  gm_min  = gm;
        if (gm  > gm_max)  gm_max  = gm;

        // Total Plantar Pressure & Regional Normalization
        float p_total = h + m + fo + t;
        last_p_total = p_total;
        float p_safe = (p_total > 0.001f) ? p_total : 0.001f;
        float p_norm = p_total / standing_total_baseline;
        p_norm_vals[i] = p_norm;

        if (p_norm < p_norm_min) p_norm_min = p_norm;
        if (p_norm > p_norm_max) p_norm_max = p_norm;

        float hr = h / p_safe;
        heel_ratios[i] = hr;
        heel_ratio_sum += hr;
    }

    currentTotalPressure = last_p_total;

    // SVM Standard Deviation
    float svm_mean = svm_sum / WINDOW_SIZE;
    float var_sum = 0.0f;
    for (int i = 0; i < WINDOW_SIZE; i++) {
        float diff = svm_vals[i] - svm_mean;
        var_sum += diff * diff;
    }
    float svm_std = sqrtf(var_sum / WINDOW_SIZE);

    // Dynamic Jerk
    float max_jerk = 0.0f;
    const float dt = 1.0f / SAMPLE_RATE_HZ; // 0.02 s
    for (int i = 1; i < WINDOW_SIZE; i++) {
        float jerk = fabsf(svm_vals[i] - svm_vals[i - 1]) / dt;
        if (jerk > max_jerk) max_jerk = jerk;
    }

    f.SVM_max = svm_max;
    f.SVM_min = svm_min;
    f.SVM_range = svm_max - svm_min;
    f.SVM_std = svm_std;
    f.GM_max = gm_max;
    f.GM_range = gm_max - gm_min;
    f.Jerk_max = max_jerk;
    f.P_total_min_ratio = p_norm_min;
    f.P_drop_range = p_norm_max - p_norm_min;
    f.Heel_ratio_mean = heel_ratio_sum / WINDOW_SIZE;

    return f;
}

// ======================== ARDUINO SETUP & MAIN LOOP =========================
void setup() {
    Serial.begin(115200);
    delay(500);
    Serial.println("\n=== SMART INSOLE FALL DETECTION FIRMWARE v2.1 (ESP32-C3) ===");
    Serial.printf("[CFG] Preset %d Activated: Stillness Window=%d ms, Impact Threshold=%.1f m/s^2\n",
                  USER_PROFILE_PRESET, STILLNESS_CONFIRMATION_MS, IMPACT_SHOCK_THRESH_MPS2);

    pinMode(PIN_BUZZER, OUTPUT);
    digitalWrite(PIN_BUZZER, BUZZER_OFF);

    analogReadResolution(10); // 10-bit ADC (0 - 1023 counts)

    initMPU6500();
    calibrateZeroTare();

    // Initialize NEO-6M GPS UART1 @ 9600 baud
    gpsSerial.begin(9600, SERIAL_8N1, GPS_RX_PIN, GPS_TX_PIN);
    Serial.printf("[GPS] UART1 initialized at 9600 baud (RX=%d, TX=%d).\n", GPS_RX_PIN, GPS_TX_PIN);

    // Initialize Wi-Fi and Blynk non-blockingly with ESP32-C3 Super Mini TX power fix
    WiFi.mode(WIFI_STA);
    WiFi.begin(ssid, pass);
    WiFi.setTxPower(WIFI_POWER_8_5dBm);
    Blynk.config(BLYNK_AUTH_TOKEN);
    timer.setInterval(1000L, sendTelemetry);
    Serial.println("[NET] Wi-Fi (STA, 8.5 dBm) and Blynk initialized non-blockingly.");

    // 50 Hz Hardware Timer Interrupt (Core 2.x and 3.x compatible)
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
    sampleTimer = timerBegin(1000000); // 1 MHz tick (1 us)
    timerAttachInterrupt(sampleTimer, &onSampleTimer);
    timerAlarm(sampleTimer, SAMPLE_INTERVAL_US, true, 0);
#else
    sampleTimer = timerBegin(0, 80, true);
    timerAttachInterrupt(sampleTimer, &onSampleTimer, true);
    timerAlarmWrite(sampleTimer, SAMPLE_INTERVAL_US, true);
    timerAlarmEnable(sampleTimer);
#endif

    Serial.println("[SYS] 50 Hz Hardware Sampling Timer Started.");
    Serial.println("[SYS] System Armed in Monitoring State.");
}

void loop() {
    // Non-blocking NEO-6M GPS UART drain (capped per iteration to protect 50 Hz timing)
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

    // Priority 1: Deterministic 50 Hz IMU + FSR sampling & OIN-10 inference
    if (sampleReadyFlag) {
        sampleReadyFlag = false;

        float ax, ay, az, gx, gy, gz;
        readMPURaw(ax, ay, az, gx, gy, gz);

        currentGForce = sqrtf(ax * ax + ay * ay + az * az) / GRAVITY_EARTH;

        // Read Plantar FSRs (Heel-to-Toe) and subtract tare
        float h  = max(0.0f, (float)analogRead(PIN_FSR_HEEL)  - tare_heel);
        float m1 = max(0.0f, (float)analogRead(PIN_FSR_MID_1) - tare_mid1);
        float m2 = max(0.0f, (float)analogRead(PIN_FSR_MID_2) - tare_mid2);
        float t  = max(0.0f, (float)analogRead(PIN_FSR_TOE)   - tare_toe);

        latest_fsr_heel = h;
        latest_fsr_mid1 = m1;
        latest_fsr_mid2 = m2;
        latest_fsr_toe  = t;

        // Write to circular buffers
        buf_ax[writeIndex]   = ax;
        buf_ay[writeIndex]   = ay;
        buf_az[writeIndex]   = az;
        buf_gx[writeIndex]   = gx;
        buf_gy[writeIndex]   = gy;
        buf_gz[writeIndex]   = gz;
        buf_heel[writeIndex] = h;
        buf_mid1[writeIndex] = m1;
        buf_mid2[writeIndex] = m2;
        buf_toe[writeIndex]  = t;

        writeIndex = (writeIndex + 1) % WINDOW_SIZE;
        samplesCollected++;

        // Evaluate Window Every STEP_SIZE Samples (50% Overlap)
        if (samplesCollected >= WINDOW_SIZE && (samplesCollected % STEP_SIZE == 0)) {
            float currentPlantarPressure = 0.0f;
            OINFeatures features = extractWindowFeatures(currentPlantarPressure);

            // Level 1: Decision Tree Classification
            int rawPrediction = classify_oin_window(features);

            // Level 2: Causal 2-of-3 Temporal Confirmation Filter
            windowHistory[0] = windowHistory[1];
            windowHistory[1] = windowHistory[2];
            windowHistory[2] = rawPrediction;
            int confirmedCount = windowHistory[0] + windowHistory[1] + windowHistory[2];
            bool temporalTrigger = (confirmedCount >= 2);

            // Dual-Path Triggering:
            // Path 1 (Hard Impact Falls): Peak acceleration > threshold or violent jerk
            bool hardFallTrigger = temporalTrigger && (features.SVM_max > IMPACT_SHOCK_THRESH_MPS2 || features.Jerk_max > 200.0f);

            // Path 2 (Soft/Damped Falls - F07/F10): Moderate impact shock + severe plantar unloading
            bool softFallTrigger = (features.SVM_max > 14.0f) && (features.P_total_min_ratio < 0.20f) && (features.P_drop_range > 0.40f);

            // Fall State Machine Execution
            switch (currentState) {
                case STATE_MONITORING:
                    if (hardFallTrigger || softFallTrigger) {
                        lastImpactG = features.SVM_max / GRAVITY_EARTH;
                        Serial.println(hardFallTrigger ? "[ALERT] Hard Impact Trigger!" : "[ALERT] Soft/Damped Fall Trigger!");
                        currentState = STATE_IMPACT_DETECTED;
                        stateTimerStart = millis();
                    }
                    break;

                case STATE_IMPACT_DETECTED:
                    if ((features.SVM_max / GRAVITY_EARTH) > lastImpactG) {
                        lastImpactG = features.SVM_max / GRAVITY_EARTH;
                    }
                    // Allow 1.0 second for mechanical impact dynamics to settle
                    if (millis() - stateTimerStart >= 1000) {
                        currentState = STATE_CONFIRMING_STILLNESS;
                        stateTimerStart = millis();
                    }
                    break;

                case STATE_CONFIRMING_STILLNESS:
                    // Check for post-impact immobility over the configurable STILLNESS_CONFIRMATION_MS window:
                    // 1) SVM_std < threshold (low body acceleration variance)
                    // 2) GM_max < 1.0 rad/s (motionless limbs)
                    // 3) currentPlantarPressure < 35% of standing baseline (victim collapsed off feet)
                    if (features.SVM_std < STILLNESS_SVM_STD_MAX &&
                        features.GM_max < 1.0f &&
                        currentPlantarPressure < (standing_total_baseline * 0.35f))
                    {
                        if (millis() - stateTimerStart >= STILLNESS_CONFIRMATION_MS) {
                            Serial.println("[CONFIRMED] Post-impact immobility confirmed! Triggering Countdown.");
                            manualBuzzerActive = false;
                            currentState = STATE_ALERT_COUNTDOWN;
                            stateTimerStart = millis();
                        }
                    } else {
                        // User recovered or resumed moving (running, jumping, ADL false alarm)
                        Serial.println("[REJECTED] Movement or weight-bearing resumed post-impact. False alarm suppressed.");
                        currentState = STATE_MONITORING;
                    }
                    break;

                case STATE_ALERT_COUNTDOWN:
                    // Beep buzzer intermittently (works locally even when Wi-Fi is offline)
                    if ((millis() / 500) % 2 == 0) {
                        digitalWrite(PIN_BUZZER, BUZZER_ON);
                    } else {
                        digitalWrite(PIN_BUZZER, BUZZER_OFF);
                    }

                    // Countdown Expiry: Dispatch Emergency Alert via Blynk Cloud + GPS
                    if (millis() - stateTimerStart >= COUNTDOWN_DURATION_MS) {
                        digitalWrite(PIN_BUZZER, BUZZER_ON);
                        currentState = STATE_ALARM_DISPATCHED;
                        Serial.println("=================================================");
                        Serial.println(">>> EMERGENCY ALERT DISPATCHED: FALL CONFIRMED! <<<");
                        Serial.println(">>> Dispatching Blynk Cloud Event & GPS Link...  <<<");
                        Serial.println("=================================================");
                        dispatchBlynkFallAlert();
                    }
                    break;

                case STATE_ALARM_DISPATCHED:
                    // Keep local buzzer active and dispatch/refresh Blynk cloud alert respecting ALERT_COOLDOWN_MS
                    digitalWrite(PIN_BUZZER, BUZZER_ON);
                    dispatchBlynkFallAlert();
                    break;
            }
        }
    }

    // Non-blocking Blynk & Telemetry service (skipped if Wi-Fi is offline so local detection/buzzer stays responsive)
    if (WiFi.status() == WL_CONNECTED) {
        Blynk.run();
    }
    timer.run();
}
