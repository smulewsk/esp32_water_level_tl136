/* Setup portal: open access point "WaterLevel-Setup", form at http://192.168.4.1 */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_wifi.h"
#include "esp_netif.h"
#include "esp_http_server.h"
#include "esp_system.h"

#include "common.h"

static const char *TAG = "ap_config";

#define AP_SSID            "WaterLevel-Setup"
#define AP_CHANNEL         1
#define AP_MAX_STA         2
#define AP_MODE_TIMEOUT_MS (5 * 60 * 1000)

/* %% = literal percent sign (the page is a printf format) */
static const char *HTML_PAGE =
    "<!DOCTYPE html><html><head><meta charset='utf-8'>"
    "<meta name='viewport' content='width=device-width,initial-scale=1'>"
    "<title>Water level sensor setup</title><style>"
    "body{font-family:sans-serif;max-width:440px;margin:28px auto;padding:0 14px;background:#f0f2f5}"
    "h1{font-size:1.3em;color:#222}"
    ".card{background:#fff;border-radius:8px;padding:16px;margin-bottom:14px;box-shadow:0 1px 4px rgba(0,0,0,.12)}"
    "label{display:block;font-size:.82em;color:#666;margin:10px 0 3px}"
    "input{width:100%%;box-sizing:border-box;padding:7px 9px;border:1px solid #ccc;border-radius:5px}"
    "button{margin-top:16px;width:100%%;padding:11px;background:#0078d4;color:#fff;border:none;border-radius:6px;font-size:1em}"
    "p{font-size:.78em;color:#888}"
    "</style></head><body><h1>Water level sensor</h1>"
    "<p>Device %s, firmware %s</p>"
    "<form method='POST' action='/save'>"
    "<div class='card'><b>WiFi</b>"
    "<label>SSID</label><input name='ssid' value='%s' maxlength='32'>"
    "<label>Password</label><input name='pass' type='password' value='%s' maxlength='64'>"
    "</div><div class='card'><b>MQTT broker</b>"
    "<label>URI (mqtt://192.168.1.10, mqtts://host:8883)</label><input name='mqtt_uri' value='%s' maxlength='127'>"
    "<label>Username (optional)</label><input name='mqtt_user' value='%s' maxlength='63'>"
    "<label>Password (optional)</label><input name='mqtt_pass' type='password' value='%s' maxlength='63'>"
    "<label>Topic prefix (no '/')</label><input name='mqtt_topic' value='%s' maxlength='40'>"
    "</div><button type='submit'>Save &amp; restart</button>"
    "<p>Tank geometry and the sensor range are set over MQTT (see README).</p>"
    "</form></body></html>";

static int hexval(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

static void url_decode(char *dst, size_t dst_len, const char *src, size_t src_len)
{
    size_t di = 0;
    for (size_t i = 0; i < src_len && di < dst_len - 1; i++) {
        if (src[i] == '%' && i + 2 < src_len && hexval(src[i + 1]) >= 0 && hexval(src[i + 2]) >= 0) {
            char b = (char)(hexval(src[i + 1]) * 16 + hexval(src[i + 2]));
            if (b != '\0') dst[di++] = b;
            i += 2;
        } else if (src[i] == '+') {
            dst[di++] = ' ';
        } else {
            dst[di++] = src[i];
        }
    }
    dst[di] = '\0';
}

static bool extract_field(const char *body, const char *field, char *out, size_t out_len)
{
    size_t flen = strlen(field);
    const char *p = NULL;
    if (strncmp(body, field, flen) == 0 && body[flen] == '=') {
        p = body + flen + 1;
    } else {
        for (const char *s = body; *s; s++) {
            if (*s == '&' && strncmp(s + 1, field, flen) == 0 && s[1 + flen] == '=') {
                p = s + 2 + flen;
                break;
            }
        }
    }
    if (!p) return false;
    const char *end = strchr(p, '&');
    url_decode(out, out_len, p, end ? (size_t)(end - p) : strlen(p));
    return true;
}

/* HTML attribute escaping for values put back into the form */
static void html_escape(char *dst, size_t dst_len, const char *src)
{
    size_t di = 0;
    for (; *src && di + 6 < dst_len; src++) {
        const char *rep = NULL;
        switch (*src) {
        case '\'': rep = "&#39;"; break;
        case '"':  rep = "&quot;"; break;
        case '<':  rep = "&lt;"; break;
        case '>':  rep = "&gt;"; break;
        case '&':  rep = "&amp;"; break;
        }
        if (rep) { size_t l = strlen(rep); memcpy(dst + di, rep, l); di += l; }
        else dst[di++] = *src;
    }
    dst[di] = '\0';
}

static esp_err_t get_handler(httpd_req_t *req)
{
    config_t *c = get_config_ptr();
    char ssid[200], pass[400], uri[800], user[400], mpass[400], topic[300];
    html_escape(ssid, sizeof(ssid), c->wifi_ssid);
    html_escape(pass, sizeof(pass), c->wifi_pass);
    html_escape(uri, sizeof(uri), c->mqtt_uri);
    html_escape(user, sizeof(user), c->mqtt_user);
    html_escape(mpass, sizeof(mpass), c->mqtt_pass);
    html_escape(topic, sizeof(topic), c->mqtt_topic[0] ? c->mqtt_topic : CONFIG_MQTT_TOPIC);

    uint8_t mac[6] = { 0 };
    esp_wifi_get_mac(WIFI_IF_STA, mac);
    char id[13];
    snprintf(id, sizeof(id), "%02X%02X%02X%02X%02X%02X", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);

    int needed = snprintf(NULL, 0, HTML_PAGE, id, FW_VERSION, ssid, pass, uri, user, mpass, topic);
    char *html = malloc((size_t)needed + 1);
    if (!html) {
        httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Out of memory");
        return ESP_FAIL;
    }
    snprintf(html, (size_t)needed + 1, HTML_PAGE, id, FW_VERSION, ssid, pass, uri, user, mpass, topic);
    httpd_resp_set_type(req, "text/html");
    httpd_resp_send(req, html, needed);
    free(html);
    return ESP_OK;
}

static esp_err_t save_handler(httpd_req_t *req)
{
    char body[768];
    int content_len = req->content_len;
    if (content_len <= 0 || content_len >= (int)sizeof(body)) {
        httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Bad request");
        return ESP_FAIL;
    }
    int received = 0;
    while (received < content_len) {
        int r = httpd_req_recv(req, body + received, content_len - received);
        if (r <= 0) {
            httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Recv failed");
            return ESP_FAIL;
        }
        received += r;
    }
    body[received] = '\0';

    config_t *c = get_config_ptr();
    extract_field(body, "ssid",       c->wifi_ssid,  sizeof(c->wifi_ssid));
    extract_field(body, "pass",       c->wifi_pass,  sizeof(c->wifi_pass));
    extract_field(body, "mqtt_uri",   c->mqtt_uri,   sizeof(c->mqtt_uri));
    extract_field(body, "mqtt_user",  c->mqtt_user,  sizeof(c->mqtt_user));
    extract_field(body, "mqtt_pass",  c->mqtt_pass,  sizeof(c->mqtt_pass));
    extract_field(body, "mqtt_topic", c->mqtt_topic, sizeof(c->mqtt_topic));
    for (char *p = c->mqtt_topic; *p; p++) {
        if (*p == '/' || *p == '#' || *p == '+') *p = '_';
    }

    save_str_to_nvs("wifi_ssid",  c->wifi_ssid);
    save_str_to_nvs("wifi_pass",  c->wifi_pass);
    save_str_to_nvs("mqtt_uri",   c->mqtt_uri);
    save_str_to_nvs("mqtt_user",  c->mqtt_user);
    save_str_to_nvs("mqtt_pass",  c->mqtt_pass);
    save_str_to_nvs("mqtt_topic", c->mqtt_topic);
    ESP_LOGI(TAG, "configuration saved, restarting");

    const char *resp = "<!DOCTYPE html><html><body style='font-family:sans-serif;text-align:center;margin-top:40px'>"
                       "<h2>Saved</h2><p>The sensor restarts and connects to your network.</p></body></html>";
    httpd_resp_set_type(req, "text/html");
    httpd_resp_send(req, resp, (int)strlen(resp));

    vTaskDelay(pdMS_TO_TICKS(800));
    esp_restart();
    return ESP_OK;
}

static void led_blink_task(void *arg)
{
    bool on = false;
    for (;;) {
        on = !on;
        board_led(on);
        vTaskDelay(pdMS_TO_TICKS(500));
    }
}

void ap_config_start(void)
{
    ESP_LOGI(TAG, "setup AP '%s' at http://192.168.4.1", AP_SSID);

    esp_netif_create_default_wifi_ap();
    wifi_init_config_t wcfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&wcfg));

    wifi_config_t ap = {
        .ap = {
            .ssid = AP_SSID,
            .ssid_len = (uint8_t)strlen(AP_SSID),
            .channel = AP_CHANNEL,
            .authmode = WIFI_AUTH_OPEN,
            .max_connection = AP_MAX_STA,
        },
    };
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &ap));
    ESP_ERROR_CHECK(esp_wifi_start());

    httpd_handle_t server = NULL;
    httpd_config_t http_cfg = HTTPD_DEFAULT_CONFIG();
    http_cfg.stack_size = 8192;
    ESP_ERROR_CHECK(httpd_start(&server, &http_cfg));

    static const httpd_uri_t uri_get  = { .uri = "/",     .method = HTTP_GET,  .handler = get_handler };
    static const httpd_uri_t uri_save = { .uri = "/save", .method = HTTP_POST, .handler = save_handler };
    httpd_register_uri_handler(server, &uri_get);
    httpd_register_uri_handler(server, &uri_save);

    xTaskCreate(led_blink_task, "led_blink", 2048, NULL, tskIDLE_PRIORITY + 1, NULL);

    vTaskDelay(pdMS_TO_TICKS(AP_MODE_TIMEOUT_MS));
    ESP_LOGI(TAG, "setup timeout, restarting");
    esp_restart();
}
