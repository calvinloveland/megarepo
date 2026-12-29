#pragma once

#include <Arduino.h>

void controllerClientSetup();
void controllerPoll();
bool controllerRequestScan();
bool controllerRequestBootstrap(const String &target_id);
bool controllerPostJson(const String &path, const String &body, String *response_out = nullptr);
