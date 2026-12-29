#include <Arduino.h>

#include "config.h"
#include "model.h"
#include "controller_client.h"
#include "network.h"
#include "ui.h"

void setup() {
  Serial.begin(115200);
  delay(150);
  Serial.println();
  Serial.printf("[boot] Calnix Bootstrap Console fw=%s\n", CALNIX_FW_VERSION);

  settingsLoad();
  Serial.printf("[boot] device=%s controller=%s\n", settings.device_name.c_str(), settings.controller_url.c_str());

  controllerClientSetup();
  uiSetup();
  networkSetup();
}

void loop() {
  serialProcess();
  networkLoop();
  uiLoop();
}
