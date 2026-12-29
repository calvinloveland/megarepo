#include "network.h"
#include "config.h"
#include "model.h"
#include "controller_client.h"

#include <DNSServer.h>
#include <ESPmDNS.h>
#include <WebServer.h>
#include <WiFi.h>
#include <ArduinoJson.h>

static WebServer server(80);
static DNSServer dns;
static bool connecting = false;
static unsigned long connect_started_ms = 0;
static bool dns_started = false;
static bool reboot_scheduled = false;
static unsigned long reboot_at_ms = 0;
static bool mdns_started = false;

static String htmlEscape(const String &value) {
  String out;
  out.reserve(value.length() + 8);
  for (size_t i = 0; i < value.length(); i++) {
    char c = value[i];
    switch (c) {
      case '&': out += "&amp;"; break;
      case '<': out += "&lt;"; break;
      case '>': out += "&gt;"; break;
      case '"': out += "&quot;"; break;
      case '\'': out += "&#39;"; break;
      default: out += c; break;
    }
  }
  return out;
}

static String dashboardPage() {
  return R"HTML(<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="30"><title>Calnix Bootstrap</title>
<style>
:root{color-scheme:dark}body{margin:0;padding:18px;background:#0b1220;color:#e6edf7;font-family:system-ui,sans-serif}
.card{background:#121c2e;border:1px solid #24344f;border-radius:12px;padding:14px;margin-bottom:14px}
h1{font-size:20px;margin:0 0 6px}.muted{color:#93a4bf;font-size:13px}.badge{padding:2px 8px;border-radius:999px;border:1px solid #24344f;font-size:12px}
.ok{color:#37d67a}.warn{color:#ffbb33}.bad{color:#ff5d5d}
button{font:inherit;color:#e6edf7;background:#1c2c47;border:1px solid #24344f;border-radius:8px;padding:9px 12px;cursor:pointer;margin-right:6px}
a{color:#5aa9ff}
</style></head><body>
<h1>Calnix Bootstrap Console</h1>
<div class="muted" id="meta">loading...</div>
<div class="card" style="margin-top:14px">
  <div><strong>WiFi</strong> <span id="wifi" class="badge">-</span></div>
  <div style="margin-top:6px"><strong>Controller</strong> <span id="ctrl" class="badge">-</span></div>
  <div style="margin-top:8px" id="summary" class="muted">-</div>
  <div style="margin-top:12px"><button onclick="scan()">Scan</button><a href="/config">Settings</a></div>
</div>
<div id="targets"></div>
<script>
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function refresh(){
 const d=await (await fetch('/api/status')).json();
 document.getElementById('meta').textContent=d.device+' • fw '+d.firmware+' • '+d.ip;
 const w=document.getElementById('wifi'); w.textContent=d.wifi_connected?'connected ('+d.wifi_ssid+')':'not connected'; w.className='badge '+(d.wifi_connected?'ok':'warn');
 const c=document.getElementById('ctrl'); c.textContent=d.controller_ok?'online':'offline'; c.className='badge '+(d.controller_ok?'ok':'bad');
 document.getElementById('summary').textContent=d.summary.total+' targets • '+d.summary.done+' done • '+d.summary.running+' running • '+d.summary.errors+' errors';
 document.getElementById('targets').innerHTML=(d.targets||[]).map(t=>`<div class="card"><div><strong>${esc(t.name)}</strong> <span class="badge">${esc(t.state)}</span></div>
 <div class="muted">${esc(t.address)} • ${esc(t.user)}@${esc(t.port)}</div>
 <ul style="list-style:none;padding:0;margin:8px 0 0;font-size:13px">${(t.steps||[]).map(s=>`<li><strong>${esc(s.name)}</strong> [${esc(s.status)}] ${esc(s.detail)}</li>`).join('')}</ul>
 <div class="muted" style="margin:6px 0 10px">${esc(t.message)}</div>
 <button onclick="boot('${esc(t.id)}')">Bootstrap</button></div>`).join('')||'<div class="card muted">No targets yet.</div>';
}
async function scan(){await fetch('/api/scan',{method:'POST'});refresh();}
async function boot(id){await fetch('/api/bootstrap',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})});refresh();}
refresh();setInterval(refresh,2000);
</script></body></html>)HTML";
}

static String configPage(const String &message = "") {
  int count = WiFi.scanNetworks();
  String options = "";
  for (int i = 0; i < count && i < 20; i++) {
    String ssid = WiFi.SSID(i);
    if (ssid.length() == 0 || ssid == ap_ssid) {
      continue;
    }
    options += "<option value=\"" + htmlEscape(ssid) + "\"></option>";
  }
  String page = R"HTML(<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Calnix Bootstrap Setup</title>
<style>
:root{color-scheme:dark}body{margin:0;padding:18px;background:#0b1220;color:#e6edf7;font-family:system-ui,sans-serif}
.card{background:#121c2e;border:1px solid #24344f;border-radius:12px;padding:16px;max-width:520px;margin:0 auto}
h1{font-size:20px;margin:0 0 8px}label{display:block;margin:12px 0 4px;font-size:13px;color:#93a4bf}
input{width:100%;box-sizing:border-box;font:inherit;color:#e6edf7;background:#0e1727;border:1px solid #24344f;border-radius:8px;padding:10px}
button{margin-top:16px;width:100%;font:inherit;color:#0b1220;background:#5aa9ff;border:0;border-radius:8px;padding:11px;font-weight:600;cursor:pointer}
.muted{color:#93a4bf;font-size:13px}.ok{color:#37d67a}.err{color:#ff5d5d}a{color:#5aa9ff}
</style></head><body><div class="card">
<h1>Calnix Bootstrap Setup</h1>)HTML";
  if (message.length() > 0) {
    page += "<p class=\"ok\">" + htmlEscape(message) + "</p>";
  }
  page += "<form method=\"POST\" action=\"/save\">";
  page += "<label for=\"ssid\">WiFi SSID</label><input id=\"ssid\" name=\"ssid\" list=\"ssids\" value=\"" + htmlEscape(settings.ssid) + "\" required>";
  page += "<datalist id=\"ssids\">" + options + "</datalist>";
  page += "<label for=\"pass\">WiFi password</label><input id=\"pass\" name=\"pass\" type=\"password\" value=\"" + htmlEscape(settings.pass) + "\">";
  page += "<label for=\"controller\">Controller URL</label><input id=\"controller\" name=\"controller\" value=\"" + htmlEscape(settings.controller_url) + "\" placeholder=\"http://1337book.local:8787\">";
  page += "<label for=\"device\">Console name</label><input id=\"device\" name=\"device\" value=\"" + htmlEscape(settings.device_name) + "\">";
  page += "<button type=\"submit\">Save and reboot</button></form>";
  page += "<p class=\"muted\" style=\"margin-top:14px\">The console polls the Calnix controller over WiFi and displays bootstrap progress for new machines.</p>";
  page += "</div></body></html>";
  return page;
}

static String savedPage() {
  return R"HTML(<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="3;url=/"><title>Saved</title>
<style>body{background:#0b1220;color:#e6edf7;font-family:system-ui,sans-serif;padding:24px}pre{white-space:pre-wrap}</style></head>
<body><h1>Settings saved</h1><p>Console is rebooting and will connect to WiFi...</p></body></html>)HTML";
}

static String buildStatusJson() {
  JsonDocument doc;
  doc["device"] = settings.device_name;
  doc["firmware"] = CALNIX_FW_VERSION;
  doc["wifi_connected"] = wifi_connected;
  doc["portal_mode"] = portal_mode;
  doc["wifi_ssid"] = settings.ssid;
  doc["ip"] = local_ip;
  doc["controller_url"] = settings.controller_url;
  doc["controller_ok"] = controller.valid;
  doc["controller_error"] = controller.last_error;
  doc["auth_key_configured"] = controller.auth_key_configured;
  doc["auto_bootstrap"] = controller.auto_bootstrap;
  doc["header"] = controller.server;
  JsonObject summary = doc["summary"].to<JsonObject>();
  summary["total"] = controller.summary_total;
  summary["done"] = controller.summary_done;
  summary["running"] = controller.summary_running;
  summary["errors"] = controller.summary_errors;
  JsonArray targets = doc["targets"].to<JsonArray>();
  for (int i = 0; i < controller.target_count; i++) {
    const TargetInfo &t = controller.targets[i];
    JsonObject item = targets.add<JsonObject>();
    item["id"] = t.id;
    item["name"] = t.name;
    item["address"] = t.address;
    item["user"] = t.user;
    item["port"] = 22;
    item["state"] = t.state;
    item["current_step"] = t.current_step;
    item["message"] = t.message;
    item["tailscale_ip"] = t.tailscale_ip;
    JsonArray steps = item["steps"].to<JsonArray>();
    for (int s = 0; s < t.step_count; s++) {
      JsonObject step = steps.add<JsonObject>();
      step["name"] = t.steps[s].name;
      step["status"] = t.steps[s].status;
      step["detail"] = t.steps[s].detail;
    }
  }
  String out;
  serializeJson(doc, out);
  return out;
}

static void handleRoot() {
  server.send(200, "text/html; charset=utf-8", portal_mode ? configPage() : dashboardPage());
}

static void handleConfig() {
  server.send(200, "text/html; charset=utf-8", configPage());
}

static void handleSave() {
  if (server.hasArg("ssid")) {
    settings.ssid = server.arg("ssid");
  }
  if (server.hasArg("pass")) {
    settings.pass = server.arg("pass");
  }
  if (server.hasArg("controller")) {
    settings.controller_url = server.arg("controller");
    while (settings.controller_url.endsWith("/")) {
      settings.controller_url.remove(settings.controller_url.length() - 1);
    }
  }
  if (server.hasArg("device") && server.arg("device").length() > 0) {
    settings.device_name = server.arg("device");
  }
  networkSaveSettings();
  server.send(200, "text/html; charset=utf-8", savedPage());
  networkScheduleReboot(1200);
}

static void handleApiStatus() {
  server.send(200, "application/json", buildStatusJson());
}

static void handleApiScan() {
  bool ok = controllerRequestScan();
  String payload = String("{\"ok\":") + (ok ? "true" : "false") + "}";
  server.send(ok ? 200 : 502, "application/json", payload);
}

static void handleApiBootstrap() {
  String id = server.hasArg("id") ? server.arg("id") : "";
  if (id.length() == 0 && server.hasArg("plain")) {
    JsonDocument doc;
    if (!deserializeJson(doc, server.arg("plain"))) {
      id = String((const char *)(doc["id"] | ""));
    }
  }
  bool ok = id.length() > 0 && controllerRequestBootstrap(id);
  String payload = String("{\"ok\":") + (ok ? "true" : "false") + "}";
  server.send(ok ? 200 : 502, "application/json", payload);
}

static void handleNotFound() {
  if (portal_mode) {
    server.sendHeader("Location", "http://192.168.4.1/", true);
    server.send(302, "text/plain", "");
  } else {
    server.send(404, "text/plain", "not found");
  }
}

static void setupWebRoutes() {
  server.on("/", HTTP_GET, handleRoot);
  server.on("/config", HTTP_GET, handleConfig);
  server.on("/save", HTTP_POST, handleSave);
  server.on("/api/status", HTTP_GET, handleApiStatus);
  server.on("/api/scan", HTTP_POST, handleApiScan);
  server.on("/api/bootstrap", HTTP_POST, handleApiBootstrap);
  server.onNotFound(handleNotFound);
}

static void stopDns() {
  if (dns_started) {
    dns.stop();
    dns_started = false;
  }
}

static void startPortal() {
  connecting = false;
  portal_mode = true;
  wifi_connected = false;
  WiFi.disconnect(true);
  WiFi.mode(WIFI_AP);
  uint8_t mac[6] = {0};
  WiFi.macAddress(mac);
  char suffix[8];
  snprintf(suffix, sizeof(suffix), "%02x%02x", mac[4], mac[5]);
  ap_ssid = String("calnix-bootstrap-") + suffix;
  WiFi.softAP(ap_ssid.c_str());
  local_ip = WiFi.softAPIP().toString();
  dns.start(53, "*", WiFi.softAPIP());
  dns_started = true;
  Serial.printf("[wifi] portal mode AP=%s ip=%s\n", ap_ssid.c_str(), local_ip.c_str());
}

static void beginStationConnect() {
  connecting = true;
  portal_mode = false;
  wifi_connected = false;
  connect_started_ms = millis();
  stopDns();
  if (mdns_started) {
    MDNS.end();
    mdns_started = false;
  }
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(settings.device_name.c_str());
  WiFi.begin(settings.ssid.c_str(), settings.pass.c_str());
  Serial.printf("[wifi] connecting to %s\n", settings.ssid.c_str());
}

void networkSetup() {
  WiFi.mode(WIFI_STA);
  WiFi.setHostname(settings.device_name.c_str());
  setupWebRoutes();
  server.begin();
  if (settings.ssid.length() == 0) {
    startPortal();
  } else {
    beginStationConnect();
  }
}

void networkLoop() {
  if (reboot_scheduled && (long)(millis() - reboot_at_ms) >= 0) {
    ESP.restart();
  }

  if (connecting) {
    if (WiFi.status() == WL_CONNECTED) {
      connecting = false;
      wifi_connected = true;
      portal_mode = false;
      local_ip = WiFi.localIP().toString();
      Serial.printf("[wifi] connected ip=%s rssi=%d\n", local_ip.c_str(), WiFi.RSSI());
      if (!mdns_started && MDNS.begin(settings.device_name.c_str())) {
        MDNS.addService("http", "tcp", 80);
        mdns_started = true;
      }
    } else if (millis() - connect_started_ms > WIFI_CONNECT_TIMEOUT_MS) {
      Serial.println("[wifi] connect timeout, starting setup portal");
      startPortal();
    }
  } else if (wifi_connected && WiFi.status() != WL_CONNECTED) {
    Serial.println("[wifi] connection lost, retrying");
    wifi_connected = false;
    beginStationConnect();
  }

  if (dns_started) {
    dns.processNextRequest();
  }
  server.handleClient();
}

void networkReconnect() {
  if (settings.ssid.length() == 0) {
    startPortal();
  } else {
    beginStationConnect();
  }
}

void networkSaveSettings() {
  settingsSave();
}

bool connectingWiFi() {
  return connecting;
}

void networkScheduleReboot(unsigned long delay_ms) {
  reboot_scheduled = true;
  reboot_at_ms = millis() + delay_ms;
}
