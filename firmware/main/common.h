#pragma once

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>

#include "esp_log.h"
#include "esp_err.h"

#ifdef PROJECT_VERSION
#define FW_VERSION PROJECT_VERSION
#else
#define FW_VERSION "unknown"
#endif

#define DEVICE_MODEL "esp32_water_level_tl136"

/* ---------------------------------------------------------------- config */

typedef struct {
    /* runtime parameters (NVS, changeable over MQTT) */
    int report_interval_s;
    int retry_interval_s;
    int warmup_ms;
    int sensor_range_mm;
    int sensor_offset_mm;
    int tank_full_mm;
    int tank_capacity_l;
    int battery_min_mv;
    int battery_max_mv;
    int battery_cutoff_mv;

    /* network (NVS, setup portal) */
    char wifi_ssid[33];
    char wifi_pass[65];
    char mqtt_uri[128];
    char mqtt_user[64];
    char mqtt_pass[64];
    char mqtt_topic[48];
} config_t;

void config_init(void);
config_t *get_config_ptr(void);
void config_subscribe(void);
void config_publish(void);
/* Apply a value received on <base>/config/<key>/set. Returns true if a known key was handled. */
bool config_set_from_mqtt(const char *key, const char *payload);
esp_err_t save_str_to_nvs(const char *key, const char *value);

/* ---------------------------------------------------------------- board */

void board_init(void);
void board_prepare_sleep(void);
bool board_is_charging(void);
void board_led(bool on);

/* ---------------------------------------------------------------- measurements */

typedef struct {
    int mv;
    int percent;
    bool charging;
} battery_state_t;

void battery_measure(battery_state_t *out);
void battery_publish(const battery_state_t *b);

typedef enum {
    LEVEL_OK = 0,
    LEVEL_NO_SENSOR,     /* loop current < 3.5 mA: open wire / no sensor      */
    LEVEL_OVERRANGE,     /* loop current > 21 mA: over range / short circuit */
    LEVEL_LOW_BATTERY,   /* measurement skipped to protect the cell          */
    LEVEL_ADC_ERROR,
} level_status_t;

typedef struct {
    level_status_t status;
    int raw;            /* averaged ADC counts       */
    int shunt_mv;       /* voltage on the shunt      */
    int current_ua;     /* loop current              */
} level_raw_t;

void level_measure(const battery_state_t *bat, level_raw_t *out);
void level_publish(const level_raw_t *m);

/* ---------------------------------------------------------------- network */

void wifi_platform_init(void);
void wifi_init_sta(void);
void wifi_cleanup(void);
volatile bool *get_wifi_connected_ptr(void);
int wifi_get_rssi(void);

void mqtt_app_start(void);
void mqtt_cleanup(void);
void mqtt_wait_sent(int timeout_ms);
const char *mqtt_base_topic(void);
const char *mqtt_device_id(void);
void mqtt_publish(const char *subtopic, const char *payload, int len);
void mqtt_publish_retained(const char *subtopic, const char *payload, int len);
void mqtt_publish_abs(const char *topic, const char *payload, int len, bool retain);
void mqtt_subscribe(const char *subtopic);
volatile bool *get_mqtt_connected_ptr(void);

void ha_discovery_publish(void);

void ap_config_start(void);

void ota_set_pending(const char *url);
/* Run a pending OTA (if any). Reboots on success, returns on failure. */
void ota_run_pending(void);
