/*
 * esp32_water_level_tl136 - septic tank / rain-water tank level sensor.
 *
 * Wake-up cycle:
 *   1. measure battery and the TL-136 4-20 mA loop with the radio off
 *   2. connect WiFi + MQTT, receive retained configuration
 *   3. publish level, battery, RSSI, version, configuration (+ HA discovery)
 *   4. deep sleep for report_interval (BOOT button wakes the device)
 *
 * Holding BOOT for 5 s after wake-up (or an empty configuration) starts the
 * setup access point "WaterLevel-Setup" at http://192.168.4.1.
 */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_sleep.h"
#include "driver/gpio.h"
#include "driver/rtc_io.h"

#include "common.h"

static const char *TAG = "main";

#define BUTTON_GPIO CONFIG_AP_MODE_GPIO

static bool button_held_for_5s(void)
{
    gpio_config_t io = {
        .pin_bit_mask = 1ULL << BUTTON_GPIO,
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    gpio_config(&io);

    if (gpio_get_level(BUTTON_GPIO) != 0) return false;

    ESP_LOGI(TAG, "button pressed - hold 5 s for setup mode");
    for (int i = 0; i < 50; i++) {
        board_led((i / 2) & 1);
        vTaskDelay(pdMS_TO_TICKS(100));
        if (gpio_get_level(BUTTON_GPIO) != 0) {
            board_led(false);
            return false;
        }
    }
    board_led(true);
    return true;
}

static void wait_flag(volatile bool *flag, int max_ms)
{
    for (int t = 0; !(*flag) && t < max_ms; t += 100) {
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

static void deep_sleep(int seconds)
{
    mqtt_cleanup();
    wifi_cleanup();
    board_prepare_sleep();

    if (rtc_gpio_is_valid_gpio(BUTTON_GPIO)) {
        rtc_gpio_init(BUTTON_GPIO);
        rtc_gpio_set_direction(BUTTON_GPIO, RTC_GPIO_MODE_INPUT_ONLY);
        rtc_gpio_pullup_en(BUTTON_GPIO);
        esp_sleep_enable_ext1_wakeup_io(1ULL << BUTTON_GPIO, ESP_EXT1_WAKEUP_ANY_LOW);
    }

    ESP_LOGI(TAG, "deep sleep for %d s", seconds);
    esp_deep_sleep((uint64_t)seconds * 1000000ULL);
}

static bool network_start(void)
{
    wifi_platform_init();
    wifi_init_sta();
    wait_flag(get_wifi_connected_ptr(), 10000);
    if (!*get_wifi_connected_ptr()) return false;

    mqtt_app_start();
    wait_flag(get_mqtt_connected_ptr(), 5000);
    return *get_mqtt_connected_ptr();
}

void app_main(void)
{
    esp_log_level_set("*", ESP_LOG_WARN);
    esp_log_level_set("main", ESP_LOG_INFO);
    esp_log_level_set("level", ESP_LOG_INFO);
    esp_log_level_set("tl136", ESP_LOG_INFO);
    esp_log_level_set("battery", ESP_LOG_INFO);
    esp_log_level_set("mqtt", ESP_LOG_INFO);
    esp_log_level_set("config", ESP_LOG_INFO);
    esp_log_level_set("ota", ESP_LOG_INFO);
    esp_log_level_set("ap_config", ESP_LOG_INFO);

    ESP_LOGI(TAG, "%s %s, wake-up cause %d", DEVICE_MODEL, FW_VERSION, esp_sleep_get_wakeup_cause());

    board_init();
    config_init();
    config_t *cfg = get_config_ptr();

    if (button_held_for_5s() || cfg->wifi_ssid[0] == '\0' || cfg->mqtt_uri[0] == '\0') {
        wifi_platform_init();
        ap_config_start();          /* never returns: restarts after save or timeout */
    }

    /* 1. measure with the radio off (less noise, no TX current peaks) */
    battery_state_t bat;
    level_raw_t level;
    battery_measure(&bat);
    level_measure(&bat, &level);

    /* 2. connect */
    if (!network_start()) {
        ESP_LOGE(TAG, "WiFi/MQTT not available");
        deep_sleep(cfg->retry_interval_s);
    }

    config_subscribe();
    vTaskDelay(pdMS_TO_TICKS(1000));     /* retained config/<key>/set messages arrive here */

    /* 3. publish */
    level_publish(&level);
    battery_publish(&bat);

    char buf[16];
    int len = snprintf(buf, sizeof(buf), "%d", wifi_get_rssi());
    mqtt_publish("rssi", buf, len);
    mqtt_publish_retained("version", FW_VERSION, strlen(FW_VERSION));
    config_publish();
    ha_discovery_publish();

    mqtt_wait_sent(3000);

    /* firmware update requested over MQTT? (reboots on success) */
    ota_run_pending();

    vTaskDelay(pdMS_TO_TICKS(200));

    /* 4. sleep */
    deep_sleep(cfg->report_interval_s);
}
