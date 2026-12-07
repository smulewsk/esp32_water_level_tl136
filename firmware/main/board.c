/*
 * Board support for the esp32c6_tl136 PCB.
 *
 *   IO0  ADC1_CH0  loop shunt (R11 100R) via R12/C9, BAT54S clamp
 *   IO1  ADC1_CH1  VBAT/2 (R13/R14 100k/100k)
 *   IO2  BOOT/setup button (with IO9), 10k pull-up, deep-sleep wake (ext1)
 *   IO6  TP4056 ~CHRG (open drain, R5 pull-up) - low while charging
 *   IO7  loop supply enable (Q4 -> Q3 -> MT3608 24 V), R10 pull-down
 *   IO10 status LED D5 (active high)
 *   IO12/IO13 USB D-/D+ (USB Serial/JTAG, console + flashing)
 */
#include "driver/gpio.h"
#include "common.h"

static const char *TAG = "board";

#define PWR_GPIO   CONFIG_TL136_POWER_GPIO
#define PWR_OFF    (CONFIG_TL136_POWER_ACTIVE_HIGH ? 0 : 1)

void board_init(void)
{
    /* The loop-supply pin is held low through deep sleep; release it. */
    gpio_hold_dis(PWR_GPIO);
    gpio_config_t pwr = {
        .pin_bit_mask = 1ULL << PWR_GPIO,
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_config(&pwr);
    gpio_set_level(PWR_GPIO, PWR_OFF);

#if CONFIG_STATUS_LED_GPIO >= 0
    gpio_hold_dis(CONFIG_STATUS_LED_GPIO);
    gpio_config_t led = {
        .pin_bit_mask = 1ULL << CONFIG_STATUS_LED_GPIO,
        .mode = GPIO_MODE_OUTPUT,
    };
    gpio_config(&led);
    gpio_set_level(CONFIG_STATUS_LED_GPIO, 0);
#endif

#if CONFIG_CHG_STAT_GPIO >= 0
    gpio_config_t chg = {
        .pin_bit_mask = 1ULL << CONFIG_CHG_STAT_GPIO,
        .mode = GPIO_MODE_INPUT,          /* external 10k pull-up (R5) */
    };
    gpio_config(&chg);
#endif
    ESP_LOGD(TAG, "board initialised");
}

void board_prepare_sleep(void)
{
    /* Make sure the 24 V boost stays off while sleeping (R10 also pulls it down). */
    gpio_set_level(PWR_GPIO, PWR_OFF);
    gpio_hold_en(PWR_GPIO);
#if CONFIG_STATUS_LED_GPIO >= 0
    gpio_set_level(CONFIG_STATUS_LED_GPIO, 0);
    gpio_hold_en(CONFIG_STATUS_LED_GPIO);
#endif
}

bool board_is_charging(void)
{
#if CONFIG_CHG_STAT_GPIO >= 0
    return gpio_get_level(CONFIG_CHG_STAT_GPIO) == 0;
#else
    return false;
#endif
}

void board_led(bool on)
{
#if CONFIG_STATUS_LED_GPIO >= 0
    gpio_set_level(CONFIG_STATUS_LED_GPIO, on ? 1 : 0);
#else
    (void)on;
#endif
}
