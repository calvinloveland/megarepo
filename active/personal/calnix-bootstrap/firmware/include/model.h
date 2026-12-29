#pragma once

#include <Arduino.h>

#define MAX_TARGETS 8
#define MAX_STEPS 4

struct StepInfo {
  String name;
  String status;
  String detail;
};

struct TargetInfo {
  String id;
  String name;
  String address;
  String user;
  String state;
  String current_step;
  String message;
  String hostname;
  String tailscale_ip;
  StepInfo steps[MAX_STEPS];
  int step_count = 0;
};

struct ControllerData {
  bool valid = false;
  bool auth_key_configured = false;
  bool auto_bootstrap = false;
  String server;
  String version;
  int summary_total = 0;
  int summary_done = 0;
  int summary_running = 0;
  int summary_errors = 0;
  TargetInfo targets[MAX_TARGETS];
  int target_count = 0;
  int selected = 0;
  unsigned long last_success_ms = 0;
  String last_error;
};

struct Settings {
  String ssid;
  String pass;
  String controller_url;
  String device_name;
  bool portal_error = false;
  String portal_error_message;
};

extern Settings settings;
extern ControllerData controller;
extern bool wifi_connected;
extern bool portal_mode;
extern String ap_ssid;
extern String local_ip;

void settingsLoad();
void settingsSave();
void settingsReset();
String deviceDefaultName();
void serialProcess();
