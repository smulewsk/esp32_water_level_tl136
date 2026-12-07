/* Home Assistant MQTT discovery: one device with a set of sensors. */
#include "common.h"

#if CONFIG_HA_DISCOVERY

typedef struct {
    const char *id;         /* object id suffix            */
    const char *name;
    const char *state;      /* subtopic                    */
    const char *tpl;        /* value template              */
    const char *unit;       /* may be NULL                 */
    const char *dev_class;  /* may be NULL                 */
    const char *icon;       /* may be NULL                 */
    bool diagnostic;
} ha_sensor_t;

static const ha_sensor_t s_sensors[] = {
    { "level_pct", "Level",          "level",   "{{ value_json.percent }}",    "%",   NULL,               "mdi:water-percent", false },
    { "level_mm",  "Level height",   "level",   "{{ value_json.mm }}",         "mm",  "distance",         "mdi:arrow-expand-vertical", false },
    { "volume",    "Volume",         "level",   "{{ value_json.liters }}",     "L",   "volume_storage",   NULL, false },
    { "status",    "Sensor status",  "level",   "{{ value_json.status }}",     NULL,  NULL,               "mdi:check-network", true },
    { "loop_ma",   "Loop current",   "level",   "{{ value_json.ma }}",         "mA",  "current",          NULL, true },
    { "bat_v",     "Battery voltage","battery", "{{ value_json.voltage }}",    "V",   "voltage",          NULL, true },
    { "bat_pct",   "Battery",        "battery", "{{ value_json.percent }}",    "%",   "battery",          NULL, false },
    { "rssi",      "WiFi signal",    "rssi",    "{{ value }}",                 "dBm", "signal_strength",  NULL, true },
};

void ha_discovery_publish(void)
{
    const config_t *c = get_config_ptr();
    const char *id = mqtt_device_id();
    const char *base = mqtt_base_topic();
    int expire = c->report_interval_s * 3 + 120;

    for (size_t i = 0; i < sizeof(s_sensors) / sizeof(s_sensors[0]); i++) {
        const ha_sensor_t *s = &s_sensors[i];
        if (strcmp(s->id, "volume") == 0 && c->tank_capacity_l <= 0) continue;

        char topic[128];
        char payload[640];
        snprintf(topic, sizeof(topic), "homeassistant/sensor/%s_%s/config", id, s->id);

        int n = snprintf(payload, sizeof(payload),
            "{\"name\":\"%s\",\"uniq_id\":\"%s_%s\",\"stat_t\":\"%s/%s\",\"val_tpl\":\"%s\","
            "\"exp_aft\":%d",
            s->name, id, s->id, base, s->state, s->tpl, expire);
        if (s->unit)      n += snprintf(payload + n, sizeof(payload) - n, ",\"unit_of_meas\":\"%s\"", s->unit);
        if (s->dev_class) n += snprintf(payload + n, sizeof(payload) - n, ",\"dev_cla\":\"%s\"", s->dev_class);
        if (s->unit)      n += snprintf(payload + n, sizeof(payload) - n, ",\"stat_cla\":\"measurement\"");
        if (s->icon)      n += snprintf(payload + n, sizeof(payload) - n, ",\"ic\":\"%s\"", s->icon);
        if (s->diagnostic) n += snprintf(payload + n, sizeof(payload) - n, ",\"ent_cat\":\"diagnostic\"");
        n += snprintf(payload + n, sizeof(payload) - n,
            ",\"dev\":{\"ids\":[\"%s\"],\"name\":\"Water level %s\",\"mf\":\"Smart Prog\","
            "\"mdl\":\"%s\",\"sw\":\"%s\"}}",
            id, id + 6, DEVICE_MODEL, FW_VERSION);

        if (n > 0 && n < (int)sizeof(payload)) {
            mqtt_publish_abs(topic, payload, n, true);
        }
    }
}

#else
void ha_discovery_publish(void) {}
#endif
