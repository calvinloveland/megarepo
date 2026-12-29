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

static void drawScreen() {
  tft.fillScreen(COLOR_BG);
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
