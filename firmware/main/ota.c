#include <ctype.h>
#include "esp_crt_bundle.h"
#include "esp_http_client.h"
#include "esp_https_ota.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "common.h"

static const char *TAG = "ota";

#define OTA_HTTP_BUF_SIZE 4096

static char s_pending[256];

/* Called from the MQTT event handler with the payload of <base>/config/ota_url/set. */
void ota_set_pending(const char *url)
{
    while (*url && isspace((unsigned char)*url)) url++;
    strncpy(s_pending, url, sizeof(s_pending) - 1);
    s_pending[sizeof(s_pending) - 1] = '\0';
    for (int i = (int)strlen(s_pending) - 1; i >= 0 && isspace((unsigned char)s_pending[i]); i--) s_pending[i] = '\0';
}

void ota_run_pending(void)
{
    if (s_pending[0] == '\0') return;

    char clean[sizeof(s_pending)];
    strcpy(clean, s_pending);
    s_pending[0] = '\0';

    /* clear the retained trigger first, so a failing image is not retried on every wake-up */
    mqtt_publish_retained("config/ota_url/set", "", 0);
    mqtt_wait_sent(3000);

    if (strncmp(clean, "https://", 8) != 0) {
        ESP_LOGE(TAG, "only https:// URLs are accepted");
        const char *m = "{\"result\":\"rejected\"}";
        mqtt_publish("ota", m, strlen(m));
        return;
    }
    const char *started = "{\"result\":\"started\"}";
    mqtt_publish("ota", started, strlen(started));
    mqtt_wait_sent(2000);

    ESP_LOGI(TAG, "starting OTA from %s", clean);
    esp_http_client_config_t http = {
        .url = clean,
        .timeout_ms = 30000,
        .buffer_size = OTA_HTTP_BUF_SIZE,
        .buffer_size_tx = OTA_HTTP_BUF_SIZE,
        .crt_bundle_attach = esp_crt_bundle_attach,
        .keep_alive_enable = true,
    };
    esp_https_ota_config_t ota = {
        .http_config = &http,
        .partial_http_download = true,
    };

    esp_err_t ret = esp_https_ota(&ota);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "OTA failed: %s", esp_err_to_name(ret));
        char msg[96];
        int len = snprintf(msg, sizeof(msg), "{\"result\":\"failed\",\"error\":\"%s\"}", esp_err_to_name(ret));
        mqtt_publish("ota", msg, len);
        mqtt_wait_sent(2000);
        return;
    }
    ESP_LOGI(TAG, "OTA done, rebooting");
    vTaskDelay(pdMS_TO_TICKS(200));
    esp_restart();
}
