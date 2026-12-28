// Known signals for the SLA5032, from an ESP32-C3-DevKitM-1.
//   GPIO6 SCK, GPIO7 MOSI, GPIO10 CS: 32-byte frames, mode 0: counter (4 bytes, high first), then byte i = counter * 7 + i * 29
//   GPIO4 fast clock    GPIO0 and GPIO1 the same 1 MHz clock    GPIO3 UART text "SLA5032 %08x\r\n"
//   GPIO5 pulses of 25 37.5 50 100 200 ns, 250 ns apart, then 10 us low
// Commands on the USB serial port (115200), each on its own line: k<Hz> fast clock, s<Hz> SPI clock, u<baud> UART,
// d<0-3> drive strength of the SPI pins, e<0-3> of the others (3 = strongest), r1 share of time that GPIO0, 1, 4 and 5 are high, read by the ESP32 itself
// a<Hz> the same clock on all eight pins, x1 restart = back to the normal signals
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "driver/ledc.h"
#include "driver/rmt_encoder.h"
#include "driver/rmt_tx.h"
#include "driver/spi_master.h"
#include "driver/uart.h"
#include "driver/gpio.h"
#include "esp_attr.h"
#include "esp_cpu.h"
#include "esp_random.h"
#include "esp_rom_gpio.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "soc/gpio_reg.h"
#include "soc/gpio_sig_map.h"

static spi_device_handle_t spi;
static DMA_ATTR uint8_t frame[32];

static void clock_out(int timer, int channel, int pin, uint32_t hz)
{
    int bits = 1;
    while (bits < 10 && 80000000u % (hz << (bits + 1)) == 0) bits++;     // whole divider: a fractional one gave 36 % high instead of 50
    ledc_timer_config_t t = {.speed_mode = LEDC_LOW_SPEED_MODE, .timer_num = timer, .duty_resolution = bits, .freq_hz = hz, .clk_cfg = LEDC_USE_APB_CLK};
    ESP_ERROR_CHECK_WITHOUT_ABORT(ledc_timer_config(&t));
    ledc_channel_config_t c = {.speed_mode = LEDC_LOW_SPEED_MODE, .channel = channel, .timer_sel = timer, .gpio_num = pin, .duty = 1u << (bits - 1)};
    ESP_ERROR_CHECK_WITHOUT_ABORT(ledc_channel_config(&c));
}

static void spi_speed(int hz)
{
    if (spi) spi_bus_remove_device(spi);
    spi_device_interface_config_t d = {.clock_speed_hz = hz, .spics_io_num = 10, .queue_size = 1, .cs_ena_pretrans = 1, .cs_ena_posttrans = 1,
                                       .flags = SPI_DEVICE_HALFDUPLEX};
    ESP_ERROR_CHECK_WITHOUT_ABORT(spi_bus_add_device(SPI2_HOST, &d, &spi));
}

static void pulses(void)
{
    static const int width[5] = {2, 3, 4, 8, 16};                           // not 1 (12.5 ns): the ESP32-C3 then stays high for 409 us
    static rmt_symbol_word_t s[5];
    for (int i = 0; i < 5; i++) s[i] = (rmt_symbol_word_t){.level0 = 1, .duration0 = width[i], .level1 = 0, .duration1 = i < 4 ? 20 : 800};
    rmt_tx_channel_config_t c = {.gpio_num = 5, .clk_src = RMT_CLK_SRC_APB, .resolution_hz = 80000000, .mem_block_symbols = 48, .trans_queue_depth = 1};
    rmt_channel_handle_t ch;
    rmt_encoder_handle_t e;
    rmt_copy_encoder_config_t ec = {};
    rmt_transmit_config_t tc = {.loop_count = -1};
    ESP_ERROR_CHECK(rmt_new_tx_channel(&c, &ch));
    ESP_ERROR_CHECK(rmt_new_copy_encoder(&ec, &e));
    ESP_ERROR_CHECK(rmt_enable(ch));
    ESP_ERROR_CHECK(rmt_transmit(ch, e, s, sizeof s, &tc));
}

static const int pins[] = {6, 7, 10, 4, 0, 1, 5, 3};
static int strength = 0, others = 0;

static void drive(void)
{
    for (int i = 0; i < 8; i++) gpio_set_drive_capability(pins[i], i < 3 ? strength : others);
}

static void read_back(void)
{
    static const int p[4] = {0, 1, 4, 5};
    int high[4] = {}, n = 200000;
    for (int i = 0; i < 4; i++) gpio_input_enable(p[i]);
    for (int k = 0; k < n; k++) {
        uint32_t until = esp_cpu_get_cycle_count() + (esp_random() & 511);      // random moments, or we would follow the clock
        while ((int32_t)(esp_cpu_get_cycle_count() - until) < 0) {}
        uint32_t in = REG_READ(GPIO_IN_REG);
        for (int i = 0; i < 4; i++) high[i] += in >> p[i] & 1;
    }
    for (int i = 0; i < 4; i++) printf("GPIO%d high %.2f %%\n", p[i], high[i] * 100.0 / n);
}

static void same_clock(int hz)
{
    clock_out(1, 1, 0, hz);
    for (int i = 0; i < 8; i++) {
        esp_rom_gpio_pad_select_gpio(pins[i]);
        gpio_set_direction(pins[i], GPIO_MODE_OUTPUT);
        esp_rom_gpio_connect_out_signal(pins[i], LEDC_LS_SIG_OUT0_IDX + 1, false, false);
    }
}

static void command(void)
{
    static char line[24];
    static int n;
    char c;
    while (uart_read_bytes(UART_NUM_0, &c, 1, 0) == 1) {
        if (c != '\n') {
            if (n < sizeof line - 1) line[n++] = c;
            continue;
        }
        line[n] = 0; n = 0;
        int v = atoi(line + 1);
        if (v < 0 || (v == 0 && line[0] != 'd' && line[0] != 'e')) continue;
        if (line[0] == 'k') clock_out(0, 0, 4, v);
        if (line[0] == 's') spi_speed(v);
        if (line[0] == 'u') uart_set_baudrate(UART_NUM_1, v);
        if (line[0] == 'd') strength = v & 3;
        if (line[0] == 'e') others = v & 3;
        if (line[0] == 'r') read_back();
        if (line[0] == 'a') same_clock(v);
        if (line[0] == 'x') esp_restart();
        drive();
        printf("ok %s\n", line);
    }
}

void app_main(void)
{
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 256, 0, 0, NULL, 0));
    clock_out(0, 0, 4, 10000000);
    clock_out(1, 1, 0, 1000000);
    gpio_set_direction(1, GPIO_MODE_OUTPUT);
    esp_rom_gpio_connect_out_signal(1, LEDC_LS_SIG_OUT0_IDX + 1, false, false);
    pulses();

    uart_config_t u = {.baud_rate = 2000000, .data_bits = UART_DATA_8_BITS, .stop_bits = UART_STOP_BITS_1, .source_clk = UART_SCLK_APB};
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_1, 256, 512, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_NUM_1, &u));
    ESP_ERROR_CHECK(uart_set_pin(UART_NUM_1, 3, -1, -1, -1));

    spi_bus_config_t b = {.sclk_io_num = 6, .mosi_io_num = 7, .miso_io_num = -1, .quadwp_io_num = -1, .quadhd_io_num = -1};
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST, &b, SPI_DMA_CH_AUTO));
    spi_speed(20000000);
    drive();
    printf("signals running\n");

    for (uint32_t n = 0, text = 0;; n++) {
        for (int i = 0; i < 32; i++) frame[i] = i < 4 ? n >> (24 - 8 * i) : n * 7 + i * 29;
        spi_transaction_t t = {.length = 256, .tx_buffer = frame};
        spi_device_polling_transmit(spi, &t);
        size_t room;
        uart_get_tx_buffer_free_size(UART_NUM_1, &room);
        if (room > 64) {
            char s[24];
            uart_write_bytes(UART_NUM_1, s, sprintf(s, "SLA5032 %08lx\r\n", (unsigned long)text++));
        }
        if (n % 256 == 0) command();
        if (n % 4096 == 0) vTaskDelay(1);
    }
}
