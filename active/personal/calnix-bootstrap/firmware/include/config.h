#pragma once

#include <Arduino.h>

#define CALNIX_FW_VERSION "0.2.0"

// ESP32-2432S028R ("Cheap Yellow Display") pins not already set via TFT_eSPI flags.
#define TOUCH_CS_PIN 33
#define TOUCH_IRQ_PIN 36
#define TOUCH_CLK_PIN 25
#define TOUCH_MOSI_PIN 32
#define TOUCH_MISO_PIN 39

// Onboard RGB LED (active low on CYD).
#define RGB_LED_R_PIN 4
#define RGB_LED_G_PIN 16
#define RGB_LED_B_PIN 17

// Display geometry after setRotation(1).
#define UI_WIDTH 320
#define UI_HEIGHT 240

// Controller polling and WiFi timings.
#define WIFI_CONNECT_TIMEOUT_MS 15000UL
#define CONTROLLER_POLL_INTERVAL_MS 2000UL
#define CONTROLLER_HTTP_TIMEOUT_MS 2500UL
#define UI_REFRESH_INTERVAL_MS 500UL
#define SCAN_REQUEST_MIN_INTERVAL_MS 3000UL
