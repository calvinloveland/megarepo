#pragma once

#include <Arduino.h>

void networkSetup();
void networkLoop();
void networkReconnect();
void networkSaveSettings();
void networkScheduleReboot(unsigned long delay_ms = 750);
bool connectingWiFi();
