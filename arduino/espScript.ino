#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <math.h>

// WIFI AND BACKEND CONFIGURATION
const char* WIFI_SSID = "Your wifi name";
const char* WIFI_PASSWORD = "Your wifi password";

// Deployed backend (Render). Works from any Wi-Fi with internet.
const char* API_URL =
    "https://breathboard-api.onrender.com/api/readings";

const char* DEVICE_API_KEY = "ace92d18625df51f70b210005cd630c2d268dd3c1a81f4e7f8230cfa8318ea1d";
const char* DEVICE_ID = "esp32_air_01";
const unsigned CALIBRATION_VERSION = 1;

// SENSOR PIN CONFIGURATION
constexpr int DUST_LED = 25;
constexpr int DUST_ADC = 34;
constexpr int MQ135_ADC = 35;
constexpr int MQ7_ADC = 32;

// SAMPLING CONFIGURATION
constexpr unsigned DUST_SAMPLES = 20;
constexpr unsigned MQ_SAMPLES = 50;
constexpr unsigned WINDOW = 5;

constexpr uint32_t SAMPLE_INTERVAL = 1000;
constexpr uint32_t UPLOAD_INTERVAL = 5000;

// DATA STRUCTURE AND VARIABLES
struct Frame {
  float dust;
  float mq135;
  float mq7;
};
Frame history[WINDOW];

unsigned count = 0;
unsigned pos = 0;

uint32_t lastSample = 0;
uint32_t lastUpload = 0;

unsigned long sequence = 0;

// Retry WiFi connection every 10 seconds if disconnected
uint32_t lastWifiRetry = 0;
constexpr uint32_t WIFI_RETRY_INTERVAL = 10000;

// WIFI EVENT HANDLING
void onWiFiConnected(
    WiFiEvent_t event,
    WiFiEventInfo_t info
) {

  Serial.println();
  Serial.println("================================");
  Serial.println("WIFI CONNECTED SUCCESSFULLY");
  Serial.println("================================");

  Serial.print("SSID: ");
  Serial.println(WiFi.SSID());

  Serial.print("ESP32 IP Address: ");
  Serial.println(WiFi.localIP());

  Serial.print("Gateway IP: ");
  Serial.println(WiFi.gatewayIP());

  Serial.print("Subnet Mask: ");
  Serial.println(WiFi.subnetMask());

  Serial.print("Signal Strength: ");
  Serial.print(WiFi.RSSI());
  Serial.println(" dBm");

  Serial.println("================================");
}
void onWiFiDisconnected(
    WiFiEvent_t event,
    WiFiEventInfo_t info
) {

  Serial.println();
  Serial.println("WiFi disconnected");

  Serial.printf(
    "Disconnection reason: %u\n",
    info.wifi_sta_disconnected.reason
  );

  Serial.println(
    "Automatic reconnection enabled"
  );
}
// GP2Y10 SENSOR SAMPLING
float readDustMv() {

  float sum = 0;

  for (unsigned i = 0; i < DUST_SAMPLES; ++i) {

    uint32_t start = micros();

    // Turn on infrared LED
    digitalWrite(DUST_LED, LOW);

    // Wait before ADC sampling
    delayMicroseconds(280);

    // Read ADC voltage in millivolts
    sum += analogReadMilliVolts(DUST_ADC);

    // Complete LED pulse duration
    while (
      (uint32_t)(micros() - start) < 320
    ) {}

    // Turn off infrared LED
    digitalWrite(DUST_LED, HIGH);

    // Complete 10 ms sampling cycle
    while (
      (uint32_t)(micros() - start) < 10000
    ) {
      delayMicroseconds(50);
    }
  }

  return sum / DUST_SAMPLES;
}

// MQ-135 AND MQ-7 SENSOR SAMPLING
float readGasMv(int pin) {

  float sum = 0;

  for (unsigned i = 0; i < MQ_SAMPLES; ++i) {

    sum += analogReadMilliVolts(pin);

    delay(2);
  }

  return sum / MQ_SAMPLES;
}

// ADC VALIDATION
bool validMv(float mv) {

  return isfinite(mv) &&
         mv >= 1 &&
         mv < 3100;
}

bool validFrame(const Frame& f) {

  return validMv(f.dust) &&
         validMv(f.mq135) &&
         validMv(f.mq7);
}

// MOVING AVERAGE SMOOTHING

Frame smoothFrame() {

  Frame f{0, 0, 0};

  for (unsigned i = 0; i < count; ++i) {

    f.dust += history[i].dust;
    f.mq135 += history[i].mq135;
    f.mq7 += history[i].mq7;
  }

  f.dust /= count;
  f.mq135 /= count;
  f.mq7 /= count;

  return f;
}

// NETWORK DIAGNOSTICS
void printNetworkDiagnostics() {

  Serial.println();
  Serial.println("--- NETWORK DIAGNOSTICS ---");

  Serial.print("ESP32 IP: ");
  Serial.println(WiFi.localIP());

  Serial.print("Gateway IP: ");
  Serial.println(WiFi.gatewayIP());

  Serial.print("Subnet Mask: ");
  Serial.println(WiFi.subnetMask());

  Serial.print("Signal Strength: ");
  Serial.print(WiFi.RSSI());
  Serial.println(" dBm");

  Serial.print("Destination: ");
  Serial.println(API_URL);
}

// SEND DATA TO FASTAPI BACKEND
void upload(const Frame& f) {

  // Verify WiFi connection
  if (WiFi.status() != WL_CONNECTED) {

    Serial.println(
      "Offline: upload skipped"
    );

    return;
  }

  // Print current network information
  printNetworkDiagnostics();

  // HTTPS client (certificate not verified; fine for a demo)
  WiFiClientSecure client;
  client.setInsecure();

  HTTPClient http;

  // Initialize HTTPS connection
  if (!http.begin(client, API_URL)) {

    Serial.println(
      "HTTP initialization failed"
    );

    return;
  }

  // Longer timeouts: HTTPS handshake + Render free tier wake-up
  http.setConnectTimeout(15000);
  http.setTimeout(15000);

  // Request headers
  http.addHeader(
    "Content-Type",
    "application/json"
  );

  http.addHeader(
    "X-Device-Key",
    DEVICE_API_KEY
  );

  // Construct JSON payload
  char json[384];

  int n = snprintf(
    json,
    sizeof(json),

    "{\"device_id\":\"%s\","
    "\"sequence\":%lu,"
    "\"dust_adc_mv\":%.4f,"
    "\"mq135_adc_mv\":%.4f,"
    "\"mq7_adc_mv\":%.4f,"
    "\"samples_valid\":true,"
    "\"calibration_version\":%u,"
    "\"simulated\":false}",

    DEVICE_ID,
    ++sequence,
    f.dust,
    f.mq135,
    f.mq7,
    CALIBRATION_VERSION
  );

  // Validate JSON formatting
  if (n < 0 || n >= (int)sizeof(json)) {

    Serial.println(
      "Payload formatting failed"
    );

    http.end();

    return;
  }

  // Display outgoing data
  Serial.println();
  Serial.println("--- OUTGOING JSON ---");
  Serial.println(json);

  // Send HTTP POST request
  Serial.println();
  Serial.println("Sending data to backend...");

  int code = http.POST(String(json));

  // Display HTTP result
  Serial.printf(
    "HTTP status: %d\n",
    code
  );

  if (code == 201) {

    Serial.println(
      "Data successfully uploaded"
    );

  } else if (code < 0) {

    Serial.print("Connection error: ");

    Serial.println(
      HTTPClient::errorToString(code)
    );

    Serial.println(
      "(If the server was asleep, the next uploads should succeed)"
    );

  } else {
    Serial.print("Server response: ");
    Serial.println(
      http.getString()
    );
  }
  // Close HTTP connection
  http.end();
  Serial.println("---------------------------");
  Serial.println();
}
// SETUP
void setup() {

  // Initialize Serial Monitor
  Serial.begin(115200);

  delay(1000);

  Serial.println();
  Serial.println("================================");
  Serial.println("AQI WIFI MONITORING SYSTEM");
  Serial.println("================================");

  // GP2Y10 LED configuration
  pinMode(DUST_LED, OUTPUT);
  digitalWrite(DUST_LED, HIGH);
  // ADC resolution
  analogReadResolution(12);
  // ADC attenuation configuration
  analogSetPinAttenuation(
    DUST_ADC, ADC_11db
  );

  analogSetPinAttenuation(
    MQ135_ADC, ADC_11db
  );

  analogSetPinAttenuation(
    MQ7_ADC, ADC_11db
  );

  Serial.println(
    "Sensor configuration complete"
  );

  // Configure WiFi station mode
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);

  // Give the power supply and WiFi hardware time to stabilize
  delay(2000);

  // Register WiFi event handlers
  WiFi.onEvent(
    onWiFiConnected,
    ARDUINO_EVENT_WIFI_STA_GOT_IP
  );

  WiFi.onEvent(
    onWiFiDisconnected,
    ARDUINO_EVENT_WIFI_STA_DISCONNECTED
  );

  // Enable automatic reconnection
  WiFi.setAutoReconnect(true);

  // Connect to WiFi
  Serial.print("Connecting to: ");
  Serial.println(WIFI_SSID);

  WiFi.begin(
    WIFI_SSID,
    WIFI_PASSWORD
  );

  lastWifiRetry = millis();

  Serial.println(
    "Sensor acquisition started"
  );

  Serial.println(
    "WiFi connecting asynchronously"
  );

  Serial.println(
    "Backend handles all pollution calculations"
  );

  Serial.println("================================");
}
// MAIN LOOP
void loop() {

  uint32_t now = millis();

  // Retry WiFi connection periodically if it is not connected
  if (WiFi.status() != WL_CONNECTED &&
      now - lastWifiRetry >= WIFI_RETRY_INTERVAL) {

    lastWifiRetry = now;
    Serial.println("WiFi disconnected. Retrying...");
    WiFi.reconnect();
  }

  // Sensor acquisition
  if (now - lastSample >= SAMPLE_INTERVAL) {

    lastSample = now;

    // Read all three sensors
    Frame raw{
      readDustMv(),
      readGasMv(MQ135_ADC),
      readGasMv(MQ7_ADC)
    };
    // Reject invalid sensor readings
    if (!validFrame(raw)) {

      count = 0;
      pos = 0;

      Serial.println(
        "Invalid ADC frame"
      );

      Serial.println(
        "Smoothing reset; upload skipped"
      );

      return;
    }
    // Store measurements in moving average buffer
    history[pos] = raw;
    pos = (pos + 1) % WINDOW;
    if (count < WINDOW) {

      ++count;
    }
    // Calculate smoothed ADC voltages
    Frame f = smoothFrame();
    // Display ADC readings
    Serial.printf(
      "ADC mV: dust=%.4f MQ135=%.4f MQ7=%.4f | WiFi=%s\n",

      f.dust,
      f.mq135,
      f.mq7,

      WiFi.status() == WL_CONNECTED
        ? "connected"
        : "offline"
    );
    // Upload after smoothing buffer is filled
    if (
      count == WINDOW &&
      millis() - lastUpload >= UPLOAD_INTERVAL
    ) {

      lastUpload = millis();

      upload(f);
    }
  }

  delay(1);
}