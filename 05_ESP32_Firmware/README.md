# ESP32-C3 Super Mini Smart Insole Fall Detection Firmware (v2.1)

This folder contains the complete, fine-tuned embedded C++ firmware for deploying the Smart Insole Fall Detection System onto an **ESP32-C3 Super Mini** microcontroller with **Blynk IoT Cloud** alerts and **NEO-6M GPS** location tracking.

Sketch files inside [`smart_insole_fall_detector/`](./smart_insole_fall_detector/):
- [`smart_insole_fall_detector.ino`](./smart_insole_fall_detector/smart_insole_fall_detector.ino) — Main firmware sketch (50 Hz ISR, OIN-10 extraction, state machine, Blynk IoT, NEO-6M GPS)
- [`decision_tree_classifier.h`](./smart_insole_fall_detector/decision_tree_classifier.h) — Pure C++ OIN-10 Decision Tree classifier ($< 50\ \mu\text{s}$ inference)

---

## 🎛️ Operational User Presets

The firmware includes 3 pre-calibrated operational modes via `#define USER_PROFILE_PRESET`:

| Preset | Mode | Stillness Window | Shock Threshold | Target Demographic / Use Case |
|---|---|---|---|---|
| **1** | `HIGH_SENSITIVITY` | $1.0\text{ s}$ | $16.0\text{ m/s}^2$ ($1.63\text{ g}$) | Sedentary / High-risk elderly; captures slow, damped falls |
| **2** | `BALANCED_DEFAULT` *(Recommended)* | $1.5\text{ s}$ | $20.0\text{ m/s}^2$ ($2.04\text{ g}$) | Standard daily living with $<1\%$ false alarm rate |
| **3** | `ACTIVE_LIFESTYLE` | $2.5\text{ s}$ | $25.0\text{ m/s}^2$ ($2.55\text{ g}$) | Highly active users, joggers; maximum false alarm suppression |

---

## ⚡ Dual-Path Triggering Mechanism

To ensure both violent falls and slow/damped falls are caught without raising false alarms:
1. **Path 1 (High-Shock Violent Falls):**
   - Triggered when temporal decision tree detects fall pattern AND acceleration peak $\text{SVM}_{\max} > \text{Threshold}$ or vector jerk $J > 200\text{ m/s}^3$.
2. **Path 2 (Soft / Damped Falls — e.g., F07 fainting against table, F10 chair slide):**
   - Triggered when moderate shock ($\text{SVM}_{\max} > 14.0\text{ m/s}^2$) is accompanied by severe plantar pressure collapse ($P_{\text{total}} < 20\%$ standing baseline and $P_{\text{drop\_range}} > 0.40$).

---

## 🔌 ESP32-C3 Super Mini Pinout & Wiring

| Component | ESP32-C3 Pin | Function | Notes |
|---|---|---|---|
| **FSR1 (Heel)** | `GPIO 3` (ADC1_CH3) | Analog Input | Voltage divider with $10\text{ k}\Omega$ pull-down; Wi-Fi safe ADC1 |
| **FSR2 (Midfoot 1)** | `GPIO 0` (ADC1_CH0) | Analog Input | Voltage divider with $10\text{ k}\Omega$ pull-down; Wi-Fi safe ADC1 |
| **FSR3 (Midfoot 2)** | `GPIO 2` (ADC1_CH2) | Analog Input | Voltage divider with $10\text{ k}\Omega$ pull-down; Wi-Fi safe ADC1 |
| **FSR4 (Toe)** | `GPIO 1` (ADC1_CH1) | Analog Input | Voltage divider with $10\text{ k}\Omega$ pull-down; Wi-Fi safe ADC1 |
| **MPU6050 / MPU6500 SDA** | `GPIO 6` | I2C Data | Fast-Mode $400\text{ kHz}$ ($3.3\text{V}$, `0x68`) |
| **MPU6050 / MPU6500 SCL** | `GPIO 7` | I2C Clock | Fast-Mode $400\text{ kHz}$ ($3.3\text{V}$, `0x68`) |
| **NEO-6M GPS TX -> RX** | `GPIO 20` | UART1 RX | $9600\text{ baud}$ (`SERIAL_8N1`) |
| **NEO-6M GPS RX <- TX** | `GPIO 21` | UART1 TX | $9600\text{ baud}$ (`SERIAL_8N1`) |
| **Alert Buzzer** | `GPIO 4` | Digital Output | Active-Low (`LOW` = ON, `HIGH` = OFF); works offline |

> **ADC Resolution Note:** The firmware keeps `analogReadResolution(10)` ($0\text{--}1023$) so ADC counts match the trained OIN-10 Decision Tree thresholds and `standing_total_baseline = 1000.0f`.

---

## ☁️ Blynk IoT Cloud Virtual Pins & Events

Telemetry updates non-blockingly every $1000\text{ ms}$ via `BlynkTimer` when connected (`WiFi.setTxPower(WIFI_POWER_8_5dBm)` applied for ESP32-C3 Super Mini RF stability):

| Virtual Pin | Direction | Payload |
|---|---|---|
| `V0` | Device -> App | FSR 1: Toe (tare-subtracted) |
| `V1` | Device -> App | FSR 2: Midfoot 1 (tare-subtracted) |
| `V2` | Device -> App | FSR 3: Midfoot 2 (tare-subtracted) |
| `V3` | Device -> App | FSR 4: Heel (tare-subtracted) |
| `V4` | Device -> App | Instantaneous G-Force ($\text{SVM} / 9.80665$) |
| `V5` | Device -> App | System Status (`"Monitoring"`, `"Impact Detected"`, `"Confirming Stillness"`, `"ALERT COUNTDOWN"`, `"FALL CONFIRMED!"`) |
| `V6` | Device -> App | Google Maps Link (`https://maps.google.com/?q=lat,lng` or `"Acquiring GPS Fix..."`) |
| `V7` | App -> Device | Remote Alarm Cancel / Reset during countdown or confirmed alarm; Manual Buzzer toggle during monitoring |

- **Emergency Cloud Event:** Calls `Blynk.logEvent("fall_alert", alertBody)` in `STATE_ALARM_DISPATCHED` with peak G-force and the Google Maps link, throttled by a 15-second `ALERT_COOLDOWN_MS`.

---

## 🛠️ Build and Flash Instructions

### Required Arduino Libraries
Install via **Sketch > Include Library > Manage Libraries...**:
- **Blynk** by Volodymyr Shymanskyy (`BlynkSimpleEsp32.h`)
- **TinyGPSPlus** by Mikal Hart (`TinyGPSPlus.h`)

### Using Arduino IDE:
1. Install **ESP32 Board Support** (`esp32 by Espressif Systems` via Boards Manager).
2. Select Board: `Tools > Board > esp32 > ESP32C3 Dev Module`.
3. Enable USB Serial logging: `Tools > USB CDC On Boot > Enabled` (required so `Serial` prints over USB while UART1 uses `GPIO 20`/`GPIO 21` for GPS).
4. Open [`smart_insole_fall_detector/smart_insole_fall_detector.ino`](./smart_insole_fall_detector/smart_insole_fall_detector.ino) (`decision_tree_classifier.h` is in the same sketch folder).
5. Connect your ESP32-C3 Super Mini via USB-C and click **Upload**.
6. Open Serial Monitor at **115200 baud** to view zero-tare calibration, Wi-Fi/Blynk status, GPS fix state, and real-time fall detection.
