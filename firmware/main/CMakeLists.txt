idf_component_register(
    SRCS
        "main.c"
        "board.c"
        "config.c"
        "wifi.c"
        "mqtt.c"
        "ha_discovery.c"
        "ap_config.c"
        "ota.c"
        "adc_manager.c"
        "battery.c"
        "level_sensor.c"
        "drivers/tl136.c"
    INCLUDE_DIRS "." "drivers"
    REQUIRES
        esp_adc
        esp_wifi
        esp_netif
        esp_event
        nvs_flash
        mqtt
        driver
        esp_http_server
        esp_http_client
        esp_https_ota
)

if(EXISTS "${CMAKE_SOURCE_DIR}/VERSION")
    file(READ "${CMAKE_SOURCE_DIR}/VERSION" PROJECT_VERSION)
    string(STRIP "${PROJECT_VERSION}" PROJECT_VERSION)
    add_compile_definitions(PROJECT_VERSION=\"${PROJECT_VERSION}\")
endif()
