// Minimal native test stand-ins for the ESP/Arduino APIs used in main.cpp.
// Run single-threaded: this verifies control flow, payloads and framing only.
#pragma once
#include <algorithm>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <unistd.h>

class StdioSerial {
public:
    void begin(int) {}
    bool available() { return true; }
    size_t readBytesUntil(char end, char *buffer, size_t n) {
        size_t len = 0;
        while (len < n) {
            int c = getchar();
            if (c == EOF || c == end) break;
            buffer[len++] = static_cast<char>(c);
        }
        return len;
    }
    void printf(const char *format, ...) {
        va_list args;
        va_start(args, format);
        vprintf(format, args);
        va_end(args);
        fflush(stdout);
    }
};
static StdioSerial Serial;
using portMUX_TYPE = int;
constexpr int portMUX_INITIALIZER_UNLOCKED = 0;
inline void portENTER_CRITICAL(int *) {}
inline void portEXIT_CRITICAL(int *) {}
static int64_t clock_us = 0;
inline int64_t esp_timer_get_time() { return clock_us; }
inline void delay(int ms) { usleep(ms * 1000); }
enum esp_gap_ble_cb_event_t {
    ESP_GAP_BLE_SCAN_PARAM_SET_COMPLETE_EVT, ESP_GAP_BLE_SCAN_START_COMPLETE_EVT,
    ESP_GAP_BLE_SCAN_RESULT_EVT, ESP_GAP_BLE_SCAN_STOP_COMPLETE_EVT
};
enum { ESP_BT_STATUS_SUCCESS, ESP_OK = 0, BLE_SCAN_TYPE_PASSIVE,
       BLE_ADDR_TYPE_PUBLIC, BLE_SCAN_FILTER_ALLOW_ALL, BLE_SCAN_DUPLICATE_DISABLE,
       ESP_GAP_SEARCH_INQ_CMPL_EVT, ESP_GAP_SEARCH_INQ_DISCARD_NUM_EVT,
       ESP_GAP_SEARCH_INQ_RES_EVT };
struct esp_ble_scan_params_t {
    int scan_type, own_addr_type, scan_filter_policy, scan_interval, scan_window, scan_duplicate;
};
struct esp_ble_gap_cb_param_t {
    struct { int status; } scan_param_cmpl, scan_start_cmpl;
    struct { int search_evt, rssi, adv_data_len; uint8_t ble_adv[62]; } scan_rst;
};
static void (*callback)(esp_gap_ble_cb_event_t, esp_ble_gap_cb_param_t *);
inline bool btStart() { return true; }
inline int esp_bluedroid_init() { return ESP_OK; }
inline int esp_bluedroid_enable() { return ESP_OK; }
inline int esp_ble_gap_register_callback(decltype(callback) cb) { callback = cb; return ESP_OK; }
inline int esp_ble_gap_start_scanning(int duration) {
    if (duration != 3) abort();  // 200 ms test run + 2 s drain, rounded up
    esp_ble_gap_cb_param_t start{};
    callback(ESP_GAP_BLE_SCAN_START_COMPLETE_EVT, &start);
    return ESP_OK;
}
inline int esp_ble_gap_set_scan_params(esp_ble_scan_params_t *p) {
    if (p->scan_type != BLE_SCAN_TYPE_PASSIVE || p->scan_duplicate != BLE_SCAN_DUPLICATE_DISABLE ||
        p->scan_interval != p->scan_window) abort();
    esp_ble_gap_cb_param_t config{};
    callback(ESP_GAP_BLE_SCAN_PARAM_SET_COMPLETE_EVT, &config);
    return ESP_OK;
}
