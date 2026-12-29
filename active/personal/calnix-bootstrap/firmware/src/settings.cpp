#include "model.h"
#include "config.h"

#include <Preferences.h>
#include <WiFi.h>

Settings settings;
ControllerData controller;
bool wifi_connected = false;
bool portal_mode = false;
String ap_ssid;
String local_ip;

static Preferences prefs;
static String serial_line;
static bool reboot_pending = false;
static unsigned long reboot_requested_ms = 0;

String deviceDefaultName() {
  uint8_t mac[6] = {0};
  WiFi.macAddress(mac);
  char buffer[32];
  snprintf(buffer, sizeof(buffer), "cyd-%02x%02x", mac[4], mac[5]);
  return String(buffer);
}

void settingsLoad() {
  prefs.begin("calnix", true);
  settings.ssid = prefs.getString("ssid", "");
  settings.pass = prefs.getString("pass", "");
  settings.controller_url = prefs.getString("controller", "http://1337book.local:8787");
  settings.device_name = prefs.getString("device", "");
  prefs.end();
  if (settings.device_name.length() == 0) {
    settings.device_name = deviceDefaultName();
  }
  while (settings.controller_url.endsWith("/")) {
    settings.controller_url.remove(settings.controller_url.length() - 1);
  }
}

void settingsSave() {
  prefs.begin("calnix", false);
  prefs.putString("ssid", settings.ssid);
  prefs.putString("pass", settings.pass);
  prefs.putString("controller", settings.controller_url);
  prefs.putString("device", settings.device_name);
  prefs.end();
}

void settingsReset() {
  prefs.begin("calnix", false);
  prefs.clear();
  prefs.end();
  settings.ssid = "";
  settings.pass = "";
  settings.controller_url = "http://1337book.local:8787";
  settings.device_name = deviceDefaultName();
}

static void scheduleReboot(unsigned long delay_ms = 750) {
  reboot_pending = true;
  reboot_requested_ms = millis() + delay_ms;
}

static String maskSecret(const String &value) {
  if (value.length() == 0) {
    return "";
  }
  return String("***") + value.length() + " chars";
}

static void printStatus() {
  Serial.println("=== Calnix bootstrap console ===");
  Serial.printf("firmware: %s\n", CALNIX_FW_VERSION);
  Serial.printf("device: %s\n", settings.device_name.c_str());
  Serial.printf("wifi_ssid: %s\n", settings.ssid.c_str());
  Serial.printf("wifi_pass: %s\n", maskSecret(settings.pass).c_str());
  Serial.printf("controller: %s\n", settings.controller_url.c_str());
  Serial.printf("wifi_connected: %s\n", wifi_connected ? "yes" : "no");
  Serial.printf("portal_mode: %s\n", portal_mode ? "yes" : "no");
  Serial.printf("ip: %s\n", local_ip.c_str());
  Serial.printf("controller_ok: %s\n", controller.valid ? "yes" : "no");
  Serial.printf("targets: %d\n", controller.target_count);
  if (controller.last_error.length() > 0) {
    Serial.printf("last_error: %s\n", controller.last_error.c_str());
  }
}

void serialProcess() {
  while (Serial.available() > 0) {
    char ch = (char)Serial.read();
    if (ch == '\r') {
      continue;
    }
    if (ch != '\n') {
      if (serial_line.length() < 512) {
        serial_line += ch;
      }
      continue;
    }
    String line = serial_line;
    serial_line = "";
    line.trim();
    if (line.length() == 0) {
      continue;
    }
    if (line == "status") {
      printStatus();
    } else if (line == "save") {
      settingsSave();
      Serial.println("settings saved (send 'reboot' to apply WiFi changes)");
    } else if (line == "reboot") {
      scheduleReboot(100);
      Serial.println("rebooting");
    } else if (line == "reset") {
      settingsReset();
      Serial.println("settings cleared; rebooting");
      scheduleReboot(100);
    } else if (line == "help") {
      Serial.println("commands: ssid=... pass=... controller=... device=... save reboot reset status");
    } else if (line.startsWith("ssid=")) {
      settings.ssid = line.substring(5);
      Serial.printf("ssid set to %s\n", settings.ssid.c_str());
    } else if (line.startsWith("pass=")) {
      settings.pass = line.substring(5);
      Serial.printf("pass set (%s)\n", maskSecret(settings.pass).c_str());
    } else if (line.startsWith("controller=")) {
      settings.controller_url = line.substring(11);
      while (settings.controller_url.endsWith("/")) {
        settings.controller_url.remove(settings.controller_url.length() - 1);
      }
      Serial.printf("controller set to %s\n", settings.controller_url.c_str());
    } else if (line.startsWith("device=")) {
      settings.device_name = line.substring(7);
      Serial.printf("device set to %s\n", settings.device_name.c_str());
    } else {
      Serial.printf("unknown command: %s\n", line.c_str());
    }
  }
  if (reboot_pending && (long)(millis() - reboot_requested_ms) >= 0) {
    ESP.restart();
  }
}
