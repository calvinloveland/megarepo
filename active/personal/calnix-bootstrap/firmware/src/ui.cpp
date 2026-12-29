#include "ui.h"
#include "config.h"
#include "model.h"
#include "network.h"
#include "controller_client.h"

#include <SPI.h>
#include <TFT_eSPI.h>

static TFT_eSPI tft = TFT_eSPI();
static SPIClass touchSPI(VSPI);

static bool touch_active = false;
static unsigned long last_touch_action_ms = 0;
static unsigned long last_refresh_ms = 0;
static unsigned long last_controller_poll_ms = 0;
static unsigned long last_activity_ms = 0;
static unsigned long screensaver_start_ms = 0;
static bool screensaver_mode = false;

static const unsigned long SCREENSAVER_IDLE_MS = 12000;
static const unsigned long SCREENSAVER_PAGE_MS = 6000;

// Palette (RGB565)
static const uint16_t COLOR_BG = 0x0841;          // very dark blue/black
static const uint16_t COLOR_PANEL = 0x18E4;       // dark navy
static const uint16_t COLOR_HEADER = 0x1166;      // deep blue
static const uint16_t COLOR_LINE = 0x2A69;
static const uint16_t COLOR_FG = 0xEF7D;          // off white
static const uint16_t COLOR_MUTED = 0x9CB3;
static const uint16_t COLOR_ACCENT = 0x4D7F;      // light blue
static const uint16_t COLOR_OK = 0x3669;          // green
static const uint16_t COLOR_WARN = 0xFD80;        // amber
static const uint16_t COLOR_BAD = 0xFA28;         // red

static void setLed(bool r, bool g, bool b) {
  // CYD RGB LED is active-low.
  digitalWrite(RGB_LED_R_PIN, r ? LOW : HIGH);
  digitalWrite(RGB_LED_G_PIN, g ? LOW : HIGH);
  digitalWrite(RGB_LED_B_PIN, b ? LOW : HIGH);
}

static uint16_t stateColor(const String &state) {
  if (state == "done" || state == "already_bootstrapped" || state == "Running") {
    return COLOR_OK;
  }
  if (state == "error" || state == "failed") {
    return COLOR_BAD;
  }
  if (state == "running") {
    return COLOR_ACCENT;
  }
  if (state == "needs_input" || state == "ready" || state == "discovered") {
    return COLOR_WARN;
  }
  return COLOR_MUTED;
}

static uint16_t stepColor(const String &status) {
  if (status == "done") return COLOR_OK;
  if (status == "running") return COLOR_ACCENT;
  if (status == "failed") return COLOR_BAD;
  if (status == "needs_input") return COLOR_WARN;
  return COLOR_MUTED;
}

static String fitText(const String &text, int maxWidth, uint8_t font) {
  tft.setTextFont(font);
  if (tft.textWidth(text, font) <= maxWidth) {
    return text;
  }
  String out = text;
  while (out.length() > 2 && tft.textWidth(out + "..", font) > maxWidth) {
    out.remove(out.length() - 1);
  }
  return out + "..";
}

static int drawWrapped(const String &text, int x, int y, int maxWidth, int lineHeight, uint16_t color, uint8_t font) {
  tft.setTextFont(font);
  tft.setTextColor(color, COLOR_BG);
  String remaining = text;
  int lines = 0;
  while (remaining.length() > 0 && lines < 4) {
    int break_at = remaining.length();
    if (tft.textWidth(remaining, font) > maxWidth) {
      int space = -1;
      for (int i = 0; i < (int)remaining.length(); i++) {
        if (remaining[i] == ' ') {
          space = i;
        }
        if (tft.textWidth(remaining.substring(0, i + 1), font) > maxWidth) {
          break_at = (space > 0) ? space : i;
          break;
        }
      }
    }
    String line = remaining.substring(0, break_at);
    line.trim();
    tft.drawString(line, x, y);
    remaining = remaining.substring(break_at);
    remaining.trim();
    y += lineHeight;
    lines++;
  }
  return y;
}

static String hostFromUrl(const String &url) {
  String rest = url;
  int scheme = rest.indexOf("://");
  if (scheme >= 0) {
    rest = rest.substring(scheme + 3);
  }
  int slash = rest.indexOf('/');
  if (slash >= 0) {
    rest = rest.substring(0, slash);
  }
  return rest;
}

static void drawPill(int x, int y, int w, int h, const String &label, uint16_t color) {
  tft.fillRoundRect(x, y, w, h, 4, color);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_BG, color);
  int tw = tft.textWidth(label, 1);
  tft.drawString(label, x + (w - tw) / 2, y + (h - 8) / 2);
}

static void drawHeader() {
  tft.fillRect(0, 0, UI_WIDTH, 28, COLOR_HEADER);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_HEADER);
  tft.drawString("CALNIX BOOTSTRAP", 8, 6);

  String status;
  uint16_t color;
  if (portal_mode) {
    status = "SETUP";
    color = COLOR_WARN;
  } else if (connectingWiFi()) {
    status = "WIFI..";
    color = COLOR_WARN;
  } else if (!wifi_connected) {
    status = "OFFLINE";
    color = COLOR_BAD;
  } else if (!controller.valid) {
    status = "NO CTRL";
    color = COLOR_BAD;
  } else {
    status = "ONLINE";
    color = COLOR_OK;
  }
  drawPill(UI_WIDTH - 76, 5, 68, 18, status, color);
}

static void drawConnectivity() {
  tft.fillRect(0, 28, UI_WIDTH, 38, COLOR_PANEL);
  tft.setTextFont(1);
  String wifi_line;
  if (portal_mode) {
    wifi_line = "AP: " + ap_ssid + "  " + local_ip;
  } else if (wifi_connected) {
    wifi_line = "WiFi: " + settings.ssid + "  " + local_ip;
  } else if (connectingWiFi()) {
    wifi_line = "WiFi: connecting to " + settings.ssid + "...";
  } else {
    wifi_line = "WiFi: not connected";
  }
  tft.setTextColor(COLOR_FG, COLOR_PANEL);
  tft.drawString(fitText(wifi_line, UI_WIDTH - 12, 1), 6, 33);

  String ctrl_line = "Ctrl: " + hostFromUrl(settings.controller_url);
  ctrl_line += controller.auth_key_configured ? "  key:ok" : "  key:missing";
  ctrl_line += "  dev:" + settings.device_name;
  tft.setTextColor(controller.valid ? COLOR_OK : COLOR_MUTED, COLOR_PANEL);
  tft.drawString(fitText(ctrl_line, UI_WIDTH - 12, 1), 6, 49);
}

static void drawPortalContent() {
  tft.setTextFont(2);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString("WiFi Setup Mode", 12, 76);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("1. Join WiFi network:", 12, 104);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_WARN, COLOR_BG);
  tft.drawString(fitText(ap_ssid, UI_WIDTH - 24, 2), 12, 122);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("2. Open in browser:", 12, 150);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString("http://" + local_ip, 12, 174);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString("Configure WiFi + controller URL", 12, 204);
}

static void drawConnectingContent() {
  tft.setTextFont(2);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString("Connecting to WiFi...", 12, 96);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString(fitText(settings.ssid, UI_WIDTH - 24, 2), 12, 128);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString("If this times out, the setup portal starts.", 12, 160);
  tft.drawString("You can also join: calnix-bootstrap-xxxx", 12, 176);
}

static void drawControllerOffline() {
  tft.setTextFont(2);
  tft.setTextColor(COLOR_BAD, COLOR_BG);
  tft.drawString("Controller offline", 12, 78);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("URL: " + fitText(settings.controller_url, UI_WIDTH - 24, 1), 12, 106);
  if (controller.last_error.length() > 0) {
    drawWrapped("Error: " + controller.last_error, 12, 124, UI_WIDTH - 24, 13, COLOR_MUTED, 1);
  }
  drawWrapped("The console keeps retrying automatically.", 12, 178, UI_WIDTH - 24, 13, COLOR_MUTED, 1);
}

static void drawNoTargets() {
  tft.setTextFont(2);
  tft.setTextColor(COLOR_OK, COLOR_BG);
  tft.drawString("Ready for new machine", 12, 76);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  int y = 106;
  y = drawWrapped("Waiting for a Calnix bootstrap host on the network...", 12, y, UI_WIDTH - 24, 14, COLOR_FG, 1);
  y += 6;
  y = drawWrapped("Boot the Calnix bootstrap image on a new machine, or add a target in the controller web UI.", 12, y, UI_WIDTH - 24, 14, COLOR_MUTED, 1);
  y += 8;
  String summary = "Targets: " + String(controller.summary_total) +
                   "  done:" + String(controller.summary_done) +
                   "  run:" + String(controller.summary_running) +
                   "  err:" + String(controller.summary_errors);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString(summary, 12, y + 4);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  String server_line = "Controller: " + controller.server + " v" + controller.version;
  tft.drawString(fitText(server_line, UI_WIDTH - 24, 1), 12, 204);
}

static void drawTargetContent() {
  if (controller.target_count <= 0) {
    drawNoTargets();
    return;
  }
  if (controller.selected >= controller.target_count) {
    controller.selected = 0;
  }
  const TargetInfo &t = controller.targets[controller.selected];

  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString(fitText(t.name, 190, 2), 10, 72);
  String state = t.state;
  uint16_t sc = stateColor(state);
  drawPill(UI_WIDTH - 104, 70, 94, 18, fitText(state, 88, 1), sc);

  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  String sub = t.address + "  " + t.user;
  if (t.tailscale_ip.length() > 0) {
    sub += "  ts:" + t.tailscale_ip;
  }
  tft.drawString(fitText(sub, UI_WIDTH - 20, 1), 10, 94);

  int y = 112;
  for (int i = 0; i < t.step_count && i < 3; i++) {
    const StepInfo &s = t.steps[i];
    uint16_t color = stepColor(s.status);
    String tag = "WAIT";
    if (s.status == "done") tag = "OK";
    else if (s.status == "skipped") tag = "SKIP";
    else if (s.status == "running") tag = "RUN";
    else if (s.status == "failed") tag = "FAIL";
    else if (s.status == "needs_input") tag = "KEY";
    drawPill(10, y, 42, 16, tag, color);
    tft.setTextFont(2);
    tft.setTextColor(COLOR_FG, COLOR_BG);
    String step_name = s.name;
    step_name.toUpperCase();
    tft.drawString(fitText(step_name, 90, 2), 58, y - 1);
    tft.setTextFont(1);
    tft.setTextColor(COLOR_MUTED, COLOR_BG);
    tft.drawString(fitText(s.detail, UI_WIDTH - 58 - 10, 1), 148, y + 3);
    y += 22;
  }

  if (t.message.length() > 0) {
    drawWrapped(t.message, 10, 188, UI_WIDTH - 20, 12, COLOR_MUTED, 1);
  }
  String footer = String(controller.selected + 1) + "/" + String(controller.target_count) +
                  "  " + String(controller.summary_done) + " done  " +
                  String(controller.summary_errors) + " err";
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString(footer, UI_WIDTH - 128, 204);
}

static void drawFooter() {
  tft.fillRect(0, 214, UI_WIDTH, 26, COLOR_PANEL);
  tft.drawFastHLine(0, 214, UI_WIDTH, COLOR_LINE);
  int w = UI_WIDTH / 3;
  tft.fillRect(0, 214, w - 2, 26, COLOR_HEADER);
  tft.fillRect(w, 214, w - 2, 26, COLOR_HEADER);
  tft.fillRect(2 * w, 214, UI_WIDTH - 2 * w, 26, COLOR_HEADER);

  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_HEADER);
  const char *labels[3] = {"SCAN", "NEXT", "BOOT"};
  for (int i = 0; i < 3; i++) {
    int x = i * w;
    int width = (i == 2) ? UI_WIDTH - x : w - 2;
    int tw = tft.textWidth(labels[i], 2);
    tft.drawString(labels[i], x + (width - tw) / 2, 219);
  }
}

static void drawScreensaverFooter(int page, int page_count) {
  tft.fillRect(0, 214, UI_WIDTH, 26, COLOR_PANEL);
  tft.drawFastHLine(0, 214, UI_WIDTH, COLOR_LINE);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_PANEL);
  tft.drawString("tap for bootstrap console", 8, 223);
  int dot_x = UI_WIDTH - 18 - (page_count - 1) * 12;
  for (int i = 0; i < page_count; i++) {
    if (i == page) {
      tft.fillCircle(dot_x + i * 12, 224, 3, COLOR_ACCENT);
    } else {
      tft.drawCircle(dot_x + i * 12, 224, 3, COLOR_MUTED);
    }
  }
}

static void drawScreensaverHeader(const String &title, int page, int page_count) {
  tft.fillRect(0, 0, UI_WIDTH, 26, COLOR_HEADER);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_HEADER);
  tft.drawString(title, 8, 5);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_HEADER);
  String right = String(page + 1) + "/" + String(page_count);
  tft.drawString(right, UI_WIDTH - 8 - tft.textWidth(right, 1), 9);
}

static String formatUptime(int seconds) {
  if (seconds < 0) seconds = 0;
  int days = seconds / 86400;
  int hours = (seconds % 86400) / 3600;
  int minutes = (seconds % 3600) / 60;
  char buffer[32];
  if (days > 0) {
    snprintf(buffer, sizeof(buffer), "%dd %dh %dm", days, hours, minutes);
  } else {
    snprintf(buffer, sizeof(buffer), "%dh %dm", hours, minutes);
  }
  return String(buffer);
}

static void drawBar(int x, int y, int width, int height, int pct, uint16_t color) {
  pct = constrain(pct, 0, 100);
  tft.drawRect(x, y, width, height, COLOR_LINE);
  int fill = (width - 2) * pct / 100;
  if (fill > 0) {
    tft.fillRect(x + 1, y + 1, fill, height - 2, color);
  }
}

static void drawScreensaverOverview() {
  const SystemStatus &s = controller.system;
  drawScreensaverHeader("CALNIX STATUS", 0, 4);
  String clock_text = s.local_time.length() > 0 ? s.local_time : "--:--";
  tft.setTextFont(4);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  int cw = tft.textWidth(clock_text, 4);
  tft.drawString(clock_text, (UI_WIDTH - cw) / 2, 36);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  String date_text = s.local_date.length() > 0 ? s.local_date : "waiting for controller";
  int dw = tft.textWidth(date_text, 2);
  tft.drawString(date_text, (UI_WIDTH - dw) / 2, 70);

  tft.fillRoundRect(18, 100, UI_WIDTH - 36, 86, 6, COLOR_PANEL);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_OK, COLOR_PANEL);
  String host = s.hostname.length() > 0 ? s.hostname : controller.server;
  tft.drawString(fitText(host, UI_WIDTH - 52, 2), 30, 108);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_FG, COLOR_PANEL);
  tft.drawString("up " + formatUptime(s.uptime_s) + "   load " + String(s.load1, 2) + " / " + String(s.cpus) + " cpu", 30, 132);
  tft.drawString("ram " + String(s.mem_used_pct) + "%   disk " + String(s.disk_used_pct) + "%", 30, 146);
  tft.setTextColor(COLOR_ACCENT, COLOR_PANEL);
  tft.drawString("tailnet " + String(s.online_peers) + "/" + String(s.total_peers) + " online", 30, 160);

  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  String net = "WiFi " + settings.ssid + "  " + local_ip;
  tft.drawString(fitText(net, UI_WIDTH - 16, 1), 8, 198);
}

static void drawScreensaverResources() {
  const SystemStatus &s = controller.system;
  drawScreensaverHeader("SYSTEM RESOURCES", 1, 4);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString(fitText(s.hostname.length() ? s.hostname : controller.server, UI_WIDTH - 16, 2), 8, 34);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString("up " + formatUptime(s.uptime_s) + "   local time " + s.local_time, 8, 56);

  int load_pct = s.cpus > 0 ? (int)(s.load1 * 100.0f / s.cpus) : 0;
  int y = 78;
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("Load", 8, y);
  tft.setTextFont(1);
  tft.drawString(String(s.load1, 2) + " / " + String(s.cpus) + " cores", 68, y + 5);
  drawBar(8, y + 20, UI_WIDTH - 16, 12, load_pct, load_pct > 85 ? COLOR_BAD : COLOR_ACCENT);

  y = 118;
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("Memory", 8, y);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString(String(s.mem_used_pct) + "% used", 82, y + 5);
  drawBar(8, y + 20, UI_WIDTH - 16, 12, s.mem_used_pct, s.mem_used_pct > 90 ? COLOR_BAD : COLOR_OK);

  y = 158;
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("Disk /", 8, y);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString(String(s.disk_used_pct) + "% used", 82, y + 5);
  drawBar(8, y + 20, UI_WIDTH - 16, 12, s.disk_used_pct, s.disk_used_pct > 90 ? COLOR_BAD : COLOR_WARN);

  tft.setTextFont(1);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString("Tailnet: " + String(s.online_peers) + " of " + String(s.total_peers) + " peers online", 8, 198);
}

static void drawScreensaverPeers() {
  const SystemStatus &s = controller.system;
  drawScreensaverHeader("TAILNET PEERS", 2, 4);
  if (s.peer_count == 0) {
    tft.setTextFont(2);
    tft.setTextColor(COLOR_MUTED, COLOR_BG);
    tft.drawString("No tailnet peer data", 12, 96);
    return;
  }
  int shown = min(s.peer_count, 6);
  int y = 38;
  for (int i = 0; i < shown; i++) {
    const PeerInfo &p = s.peers[i];
    uint16_t color = p.online ? COLOR_OK : COLOR_MUTED;
    tft.fillCircle(14, y + 8, 4, color);
    tft.setTextFont(2);
    tft.setTextColor(p.online ? COLOR_FG : COLOR_MUTED, COLOR_BG);
    tft.drawString(fitText(p.name, 150, 2), 26, y);
    tft.setTextFont(1);
    tft.setTextColor(COLOR_MUTED, COLOR_BG);
    String info = p.ip;
    if (p.os.length() > 0) {
      info += " " + p.os;
    }
    tft.drawString(fitText(info, 116, 1), UI_WIDTH - 8 - tft.textWidth(fitText(info, 116, 1), 1), y + 5);
    y += 26;
  }
  tft.setTextFont(1);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString(String(s.online_peers) + " online / " + String(s.total_peers) + " total", 8, 200);
}

static void drawScreensaverBootstrap() {
  drawScreensaverHeader("BOOTSTRAP READY", 3, 4);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_OK, COLOR_BG);
  tft.drawString("Calnix bootstrap console", 10, 36);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  int y = 62;
  tft.drawString("Netboot image: " + String(controller.netboot_available ? "ready" : "not staged"), 12, y);
  y += 16;
  tft.drawString("Tailscale key: " + String(controller.auth_key_configured ? "configured" : "missing"), 12, y);
  y += 16;
  tft.drawString("Auto bootstrap: " + String(controller.auto_bootstrap ? "on" : "off"), 12, y);
  y += 22;
  tft.setTextFont(2);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.drawString("Targets: " + String(controller.summary_total), 12, y);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString(String(controller.summary_done) + " done  " + String(controller.summary_running) + " running  " + String(controller.summary_errors) + " errors", 12, y + 22);
  int list_y = y + 46;
  for (int i = 0; i < controller.target_count && i < 3; i++) {
    const TargetInfo &t = controller.targets[i];
    tft.setTextColor(stateColor(t.state), COLOR_BG);
    tft.drawString(fitText(t.name, 140, 1) + "  " + t.state, 12, list_y + i * 14);
  }
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString("Controller: " + controller.server + "  console: " + settings.device_name, 12, 198);
}

static void drawScreensaver() {
  int page = (int)((millis() - screensaver_start_ms) / SCREENSAVER_PAGE_MS) % 4;
  if (!controller.system.valid) {
    // Fall back to the overview using whatever partial data we have.
    page = 0;
  }
  if (page == 0) {
    drawScreensaverOverview();
  } else if (page == 1) {
    drawScreensaverResources();
  } else if (page == 2) {
    drawScreensaverPeers();
  } else {
    drawScreensaverBootstrap();
  }
  drawScreensaverFooter(page, 4);
}

static void drawScreen() {
  tft.fillScreen(COLOR_BG);
  if (screensaver_mode) {
    drawScreensaver();
    return;
  }
  drawHeader();
  drawConnectivity();
  if (portal_mode) {
    drawPortalContent();
  } else if (connectingWiFi()) {
    drawConnectingContent();
  } else if (!wifi_connected) {
    drawConnectingContent();
  } else if (!controller.valid) {
    drawControllerOffline();
  } else {
    drawTargetContent();
  }
  drawFooter();
}

void uiBootScreen() {
  tft.fillScreen(COLOR_BG);
  tft.setTextColor(COLOR_ACCENT, COLOR_BG);
  tft.setTextFont(4);
  tft.drawString("CALNIX", 76, 68);
  tft.setTextFont(2);
  tft.setTextColor(COLOR_FG, COLOR_BG);
  tft.drawString("BOOTSTRAP CONSOLE", 76, 102);
  tft.setTextFont(1);
  tft.setTextColor(COLOR_MUTED, COLOR_BG);
  tft.drawString(String("firmware ") + CALNIX_FW_VERSION + "  device " + settings.device_name, 76, 132);
  tft.drawString("starting WiFi + controller...", 76, 150);
}

void uiSetup() {
  pinMode(RGB_LED_R_PIN, OUTPUT);
  pinMode(RGB_LED_G_PIN, OUTPUT);
  pinMode(RGB_LED_B_PIN, OUTPUT);
  setLed(false, false, true);

  tft.init();
  tft.setRotation(1);
  tft.fillScreen(COLOR_BG);
  pinMode(TOUCH_CS_PIN, OUTPUT);
  digitalWrite(TOUCH_CS_PIN, HIGH);
  pinMode(TOUCH_IRQ_PIN, INPUT);
  touchSPI.begin(TOUCH_CLK_PIN, TOUCH_MISO_PIN, TOUCH_MOSI_PIN, TOUCH_CS_PIN);
  last_activity_ms = millis();
  uiBootScreen();
}

static uint16_t xpt2046Read(uint8_t command) {
  touchSPI.beginTransaction(SPISettings(2500000, MSBFIRST, SPI_MODE0));
  digitalWrite(TOUCH_CS_PIN, LOW);
  touchSPI.transfer(command);
  uint8_t hi = touchSPI.transfer(0x00);
  uint8_t lo = touchSPI.transfer(0x00);
  digitalWrite(TOUCH_CS_PIN, HIGH);
  touchSPI.endTransaction();
  return (uint16_t)((((uint16_t)hi << 8) | lo) >> 3) & 0x0FFF;
}

static bool touchPressed(int *raw_x, int *raw_y) {
  if (digitalRead(TOUCH_IRQ_PIN) != LOW) {
    return false;
  }
  int x = xpt2046Read(0xD0);
  int y = xpt2046Read(0x90);
  if (x < 100 || x > 4000 || y < 100 || y > 4000) {
    return false;
  }
  *raw_x = x;
  *raw_y = y;
  return true;
}

static void handleTouch() {
  int raw_x = 0;
  int raw_y = 0;
  bool touched = touchPressed(&raw_x, &raw_y);
  if (!touched) {
    touch_active = false;
    return;
  }
  if (touch_active) {
    return;
  }
  touch_active = true;
  if (millis() - last_touch_action_ms < 250) {
    return;
  }
  last_touch_action_ms = millis();
  last_activity_ms = millis();
  if (screensaver_mode) {
    Serial.println("[touch] wake screensaver");
    screensaver_mode = false;
    last_refresh_ms = 0;
    return;
  }
  int x = map(constrain(raw_x, 200, 3900), 200, 3900, 0, UI_WIDTH);
  int y = map(constrain(raw_y, 200, 3900), 200, 3900, 0, UI_HEIGHT);
  Serial.printf("[touch] raw=%d,%d mapped=%d,%d\n", raw_x, raw_y, x, y);

  if (y >= 208) {
    int third = x / (UI_WIDTH / 3);
    if (third <= 0) {
      Serial.println("[touch] SCAN");
      controllerRequestScan();
    } else if (third == 1) {
      Serial.println("[touch] NEXT");
      if (controller.target_count > 0) {
        controller.selected = (controller.selected + 1) % controller.target_count;
      }
    } else {
      Serial.println("[touch] BOOT");
      if (controller.target_count > 0) {
        const TargetInfo &t = controller.targets[controller.selected];
        if (t.state != "done" && t.state != "already_bootstrapped" && t.state != "running") {
          controllerRequestBootstrap(t.id);
        }
      }
    }
    last_refresh_ms = 0;
    return;
  }
  if (portal_mode) {
    return;
  }
  if (controller.target_count > 1) {
    controller.selected = (controller.selected + 1) % controller.target_count;
    last_refresh_ms = 0;
  }
}

void uiLoop() {
  handleTouch();

  unsigned long now = millis();
  if (now - last_controller_poll_ms >= CONTROLLER_POLL_INTERVAL_MS) {
    last_controller_poll_ms = now;
    controllerPoll();
  }

  bool target_running = false;
  for (int i = 0; i < controller.target_count; i++) {
    if (controller.targets[i].state == "running") {
      target_running = true;
      break;
    }
  }
  if (target_running) {
    last_activity_ms = now;
    screensaver_mode = false;
  }
  if (!screensaver_mode) {
    bool eligible = controller.valid && wifi_connected && !portal_mode && !connectingWiFi() && !target_running;
    if (eligible && (unsigned long)(now - last_activity_ms) >= SCREENSAVER_IDLE_MS) {
      screensaver_mode = true;
      screensaver_start_ms = now;
      last_refresh_ms = 0;
      Serial.println("[ui] entering status screensaver");
    }
  } else {
    bool still_eligible = controller.valid && wifi_connected && !portal_mode && !connectingWiFi() && !target_running;
    if (!still_eligible) {
      screensaver_mode = false;
    }
  }

  if (now - last_refresh_ms >= UI_REFRESH_INTERVAL_MS || last_refresh_ms == 0) {
    last_refresh_ms = now;
    drawScreen();
  }

  if (portal_mode) {
    setLed(false, false, true);
  } else if (connectingWiFi() || !wifi_connected) {
    setLed(true, true, false);
  } else if (controller.valid) {
    if (controller.summary_running > 0) {
      setLed(false, true, true);
    } else if (controller.summary_errors > 0) {
      setLed(true, false, false);
    } else {
      setLed(false, true, false);
    }
  } else {
    setLed(true, false, false);
  }
}
