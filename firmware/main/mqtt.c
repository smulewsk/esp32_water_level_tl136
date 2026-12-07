#include "mqtt_client.h"
#include "esp_event.h"
#include "esp_mac.h"
#include "esp_tls.h"
#include "esp_crt_bundle.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "common.h"

static const char *TAG = "mqtt";

static esp_mqtt_client_handle_t s_client = NULL;
static volatile bool s_connected = false;

static char s_device_id[13];        /* MAC, 12 hex chars             */
static char s_base_topic[64];       /* <prefix>-<MAC>                */

static void build_ids(void)
{
    uint8_t mac[6] = { 0 };
    esp_read_mac(mac, ESP_MAC_WIFI_STA);
    snprintf(s_device_id, sizeof(s_device_id), "%02X%02X%02X%02X%02X%02X",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    snprintf(s_base_topic, sizeof(s_base_topic), "%s-%s", get_config_ptr()->mqtt_topic, s_device_id);
    ESP_LOGI(TAG, "base topic: %s", s_base_topic);
}

/* <base>/config/<key>/set -> key */
static bool parse_config_topic(const char *topic, char *key, size_t key_len)
{
    size_t blen = strlen(s_base_topic);
    const char *prefix = "/config/";
    const char *suffix = "/set";
    if (strncmp(topic, s_base_topic, blen) != 0) return false;
    topic += blen;
    if (strncmp(topic, prefix, strlen(prefix)) != 0) return false;
    topic += strlen(prefix);
    const char *slash = strchr(topic, '/');
    if (!slash || strcmp(slash, suffix) != 0) return false;
    size_t n = (size_t)(slash - topic);
    if (n == 0 || n >= key_len) return false;
    memcpy(key, topic, n);
    key[n] = '\0';
    return true;
}

static void mqtt_event_handler(void *args, esp_event_base_t base, int32_t event_id, void *event_data)
{
    esp_mqtt_event_handle_t event = event_data;
    switch ((esp_mqtt_event_id_t)event_id) {
    case MQTT_EVENT_CONNECTED:
        ESP_LOGI(TAG, "connected");
        s_connected = true;
        break;
    case MQTT_EVENT_DISCONNECTED:
        ESP_LOGI(TAG, "disconnected");
        s_connected = false;
        break;
    case MQTT_EVENT_DATA: {
        if (event->data_len == 0) break;   /* cleared retained message */
        char topic[128], key[32], payload[256];
        int tlen = event->topic_len < (int)sizeof(topic) - 1 ? event->topic_len : (int)sizeof(topic) - 1;
        memcpy(topic, event->topic, tlen);
        topic[tlen] = '\0';
        int plen = event->data_len < (int)sizeof(payload) - 1 ? event->data_len : (int)sizeof(payload) - 1;
        memcpy(payload, event->data, plen);
        payload[plen] = '\0';

        if (parse_config_topic(topic, key, sizeof(key))) {
            ESP_LOGI(TAG, "config %s = %s", key, payload);
            config_set_from_mqtt(key, payload);
        } else {
            ESP_LOGW(TAG, "unexpected topic: %s", topic);
        }
        break;
    }
    case MQTT_EVENT_ERROR:
        if (event->error_handle) {
            ESP_LOGW(TAG, "error type=%d tls=0x%x", event->error_handle->error_type,
                     event->error_handle->esp_tls_last_esp_err);
        }
        break;
    default:
        break;
    }
}

void mqtt_app_start(void)
{
    config_t *c = get_config_ptr();
    build_ids();

    esp_mqtt_client_config_t cfg = {
        .broker.address.uri = c->mqtt_uri,
        .credentials.username = c->mqtt_user[0] ? c->mqtt_user : NULL,
        .credentials.authentication.password = c->mqtt_pass[0] ? c->mqtt_pass : NULL,
        .credentials.client_id = s_base_topic,
        .session.disable_clean_session = false,
        .network.timeout_ms = 3000,
        .network.reconnect_timeout_ms = 3000,
    };
    /* mqtts:// with a public CA works out of the box with the certificate bundle */
    cfg.broker.verification.crt_bundle_attach = esp_crt_bundle_attach;

    s_client = esp_mqtt_client_init(&cfg);
    if (!s_client) {
        ESP_LOGE(TAG, "client init failed");
        return;
    }
    esp_mqtt_client_register_event(s_client, ESP_EVENT_ANY_ID, mqtt_event_handler, NULL);
    esp_mqtt_client_start(s_client);
}

void mqtt_wait_sent(int timeout_ms)
{
    if (!s_client) return;
    for (int t = 0; t < timeout_ms; t += 100) {
        if (esp_mqtt_client_get_outbox_size(s_client) == 0) break;
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

void mqtt_cleanup(void)
{
    if (s_client) {
        esp_mqtt_client_disconnect(s_client);
        esp_mqtt_client_stop(s_client);
        esp_mqtt_client_destroy(s_client);
        s_client = NULL;
        s_connected = false;
    }
}

const char *mqtt_base_topic(void) { return s_base_topic; }
const char *mqtt_device_id(void)  { return s_device_id; }

void mqtt_publish_abs(const char *topic, const char *payload, int len, bool retain)
{
    if (!s_connected || !s_client) {
        ESP_LOGW(TAG, "not connected, dropped %s", topic);
        return;
    }
    int id = esp_mqtt_client_publish(s_client, topic, payload, len, 1, retain ? 1 : 0);
    ESP_LOGI(TAG, "pub %s %.*s (id=%d)", topic, len > 120 ? 120 : len, payload, id);
}

static void publish_rel(const char *subtopic, const char *payload, int len, bool retain)
{
    char topic[160];
    snprintf(topic, sizeof(topic), "%s/%s", s_base_topic, subtopic);
    mqtt_publish_abs(topic, payload, len, retain);
}

void mqtt_publish(const char *subtopic, const char *payload, int len)
{
    publish_rel(subtopic, payload, len, CONFIG_MQTT_RETAIN);
}

void mqtt_publish_retained(const char *subtopic, const char *payload, int len)
{
    publish_rel(subtopic, payload, len, true);
}

void mqtt_subscribe(const char *subtopic)
{
    if (!s_connected || !s_client) return;
    char topic[160];
    snprintf(topic, sizeof(topic), "%s/%s", s_base_topic, subtopic);
    esp_mqtt_client_subscribe(s_client, topic, 1);
}

volatile bool *get_mqtt_connected_ptr(void)
{
    return &s_connected;
}
