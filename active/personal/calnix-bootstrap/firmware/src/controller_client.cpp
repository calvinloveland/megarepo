#include "controller_client.h"
#include "config.h"
#include "model.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>

static String jsonString(JsonVariantConst value) {
  const char *text = value.as<const char *>();
  return text ? String(text) : String();
}

static String last_logged_error = "<none>";

static void logPollState(bool ok, const String &detail) {
  String current = ok ? String("ok") : detail;
  if (current != last_logged_error) {
    last_logged_error = current;
    Serial.printf("[controller] %s%s\n", ok ? "online: " : "offline: ", detail.c_str());
  }
}

static String urlEncode(const String &value) {
  String out;
  char buffer[4];
  for (size_t i = 0; i < value.length(); i++) {
    unsigned char c = (unsigned char)value[i];
    if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
      out += (char)c;
    } else {
      snprintf(buffer, sizeof(buffer), "%%%02X", c);
      out += buffer;
    }
  }
  return out;
}

void controllerClientSetup() {
  controller.valid = false;
  controller.last_error = "not polled yet";
}

static bool parseControllerPayload(const String &payload) {
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, payload);
  if (err) {
    controller.valid = false;
    controller.last_error = String("json: ") + err.c_str();
    return false;
  }
  controller.server = jsonString(doc["server"]);
  controller.version = jsonString(doc["version"]);
  controller.auth_key_configured = doc["auth_key_configured"] | false;
  controller.auto_bootstrap = doc["auto_bootstrap"] | false;
  controller.netboot_available = doc["netboot_available"] | false;
  JsonObject summary = doc["summary"].as<JsonObject>();
  controller.summary_total = summary["total"] | 0;
  controller.summary_done = summary["done"] | 0;
  controller.summary_running = summary["running"] | 0;
  controller.summary_errors = summary["errors"] | 0;

  JsonObject sys = doc["system"].as<JsonObject>();
  controller.system.valid = !sys.isNull();
  if (controller.system.valid) {
    SystemStatus &s = controller.system;
    s.hostname = jsonString(sys["hostname"]);
    s.uptime_s = sys["uptime_s"] | 0;
    s.load1 = sys["load1"] | 0.0f;
    s.cpus = sys["cpus"] | 1;
    s.mem_used_pct = sys["mem_used_pct"] | 0;
    s.disk_used_pct = sys["disk_used_pct"] | 0;
    s.local_time = jsonString(sys["local_time"]);
    s.local_date = jsonString(sys["local_date"]);
    s.online_peers = sys["online_peers"] | 0;
    s.total_peers = sys["total_peers"] | 0;
    s.peer_count = 0;
    JsonArray peers = sys["peers"].as<JsonArray>();
    for (JsonVariant peer_value : peers) {
      if (s.peer_count >= MAX_PEERS) {
        break;
      }
      JsonObject peer = peer_value.as<JsonObject>();
      PeerInfo &p = s.peers[s.peer_count];
      p.name = jsonString(peer["name"]);
      p.ip = jsonString(peer["ip"]);
      p.os = jsonString(peer["os"]);
      p.online = peer["online"] | false;
      s.peer_count++;
    }
  }

  int count = 0;
  JsonArray targets = doc["targets"].as<JsonArray>();
  for (JsonVariant value : targets) {
    if (count >= MAX_TARGETS) {
      break;
    }
    JsonObject item = value.as<JsonObject>();
    TargetInfo &t = controller.targets[count];
    t.id = jsonString(item["id"]);
    t.name = jsonString(item["name"]);
    t.address = jsonString(item["address"]);
    t.user = jsonString(item["user"]);
    t.state = jsonString(item["state"]);
    t.current_step = jsonString(item["current_step"]);
    t.message = jsonString(item["message"]);
    t.hostname = jsonString(item["hostname"]);
    t.tailscale_ip = jsonString(item["tailscale_ip"]);
    t.step_count = 0;
    JsonArray steps = item["steps"].as<JsonArray>();
    for (JsonVariant step_value : steps) {
      if (t.step_count >= MAX_STEPS) {
        break;
      }
      JsonObject step = step_value.as<JsonObject>();
      StepInfo &s = t.steps[t.step_count];
      s.name = jsonString(step["name"]);
      s.status = jsonString(step["status"]);
      s.detail = jsonString(step["detail"]);
      t.step_count++;
    }
    count++;
  }
  controller.target_count = count;
  if (controller.selected >= count) {
    controller.selected = 0;
  }
  controller.valid = true;
  controller.last_error = "";
  controller.last_success_ms = millis();
  return true;
}

void controllerPoll() {
  if (!wifi_connected || WiFi.status() != WL_CONNECTED || settings.controller_url.length() == 0) {
    return;
  }
  String url = settings.controller_url + "/api/status?device=" + urlEncode(settings.device_name);
  HTTPClient http;
  http.setTimeout(CONTROLLER_HTTP_TIMEOUT_MS);
  http.setReuse(false);
  if (!http.begin(url)) {
    controller.valid = false;
    controller.last_error = "http.begin failed";
    logPollState(false, controller.last_error);
    return;
  }
  int code = http.GET();
  if (code == HTTP_CODE_OK) {
    String payload = http.getString();
    if (parseControllerPayload(payload)) {
      logPollState(true, settings.controller_url);
    } else {
      logPollState(false, controller.last_error);
    }
  } else {
    controller.valid = false;
    controller.last_error = code > 0 ? String("HTTP ") + code : String("controller unreachable");
    logPollState(false, controller.last_error);
  }
  http.end();
}

bool controllerPostJson(const String &path, const String &body, String *response_out) {
  if (!wifi_connected || WiFi.status() != WL_CONNECTED || settings.controller_url.length() == 0) {
    return false;
  }
  String url = settings.controller_url + path;
  HTTPClient http;
  http.setTimeout(CONTROLLER_HTTP_TIMEOUT_MS + 2500);
  http.setReuse(false);
  if (!http.begin(url)) {
    return false;
  }
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  if (response_out && code > 0) {
    *response_out = http.getString();
  }
  http.end();
  return code >= 200 && code < 300;
}

bool controllerRequestScan() {
  return controllerPostJson("/api/scan", "{}");
}

bool controllerRequestBootstrap(const String &target_id) {
  JsonDocument doc;
  doc["id"] = target_id;
  String body;
  serializeJson(doc, body);
  return controllerPostJson("/api/bootstrap", body);
}
