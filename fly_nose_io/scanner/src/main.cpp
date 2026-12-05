#include <Arduino.h>
#include <esp32-hal-bt.h>
#include <esp_bt_main.h>
#include <esp_gap_ble_api.h>
#include <esp_timer.h>
#include "enrollment.h"

namespace {
Selector enrolled[2];
struct Row {
    int64_t timestamp;
    int8_t selector;  // -1 for a clock tick
    int8_t rssi;
};
constexpr size_t capacity = 128;
Row ring[capacity];
size_t front = 0, count = 0;
portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
bool active = false;
const char *fault = nullptr;
int64_t epoch_us, last_tick;
uint32_t sequence = 0;
uint32_t scan_seconds;
esp_ble_scan_params_t params{};

void fail(const char *why) {
    portENTER_CRITICAL(&lock);
    if (!fault) fault = why;
    portEXIT_CRITICAL(&lock);
}

// Caller holds lock. Packet and watermark timestamps use one serialization point.
void enqueue(int64_t now, int8_t selector, int8_t rssi) {
    if (count == capacity) {
        fault = "queue_overflow";
        return;
    }
    ring[(front + count) % capacity] = {now, selector, rssi};
    ++count;
}

void on_gap(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *p) {
    switch (event) {
    case ESP_GAP_BLE_SCAN_PARAM_SET_COMPLETE_EVT:
        if (p->scan_param_cmpl.status != ESP_BT_STATUS_SUCCESS ||
            esp_ble_gap_start_scanning(scan_seconds) != ESP_OK) fail("scan_config");
        break;
    case ESP_GAP_BLE_SCAN_START_COMPLETE_EVT:
        if (p->scan_start_cmpl.status != ESP_BT_STATUS_SUCCESS) {
            fail("scan_start");
            break;
        }
        portENTER_CRITICAL(&lock);
        epoch_us = esp_timer_get_time();
        active = true;
        enqueue(0, -1, 0);
        portEXIT_CRITICAL(&lock);
        break;
    case ESP_GAP_BLE_SCAN_RESULT_EVT: {
        const auto &report = p->scan_rst;
        if (report.search_evt == ESP_GAP_SEARCH_INQ_CMPL_EVT ||
            report.search_evt == ESP_GAP_SEARCH_INQ_DISCARD_NUM_EVT) {
            fail("scan_ended_or_reports_discarded");
            break;
        }
        if (report.search_evt != ESP_GAP_SEARCH_INQ_RES_EVT ||
            report.rssi < -127 || report.rssi > 20 ||
            report.adv_data_len > 31) break;
        int id = enrolled_service(report.ble_adv, report.adv_data_len, enrolled);
        if (id < 0) break;
        portENTER_CRITICAL(&lock);
        if (active && !fault)
            enqueue((esp_timer_get_time() - epoch_us) / 1000, id, report.rssi);
        portEXIT_CRITICAL(&lock);
        break;
    }
    case ESP_GAP_BLE_SCAN_STOP_COMPLETE_EVT:
        fail("scan_stopped");
        break;
    default:
        break;
    }
}
}  // namespace

void setup() {
    Serial.begin(115200);
    // Start once per reset after explicit enrollment. No ambient advertising
    // data is scanned, cached, or transmitted by the application before this.
    char command[110];
    while (true) {
        if (!Serial.available()) { delay(10); continue; }
        size_t n = Serial.readBytesUntil('\n', command, sizeof(command) - 1);
        command[n] = 0;
        if (n < 99 || n > 105 || strncmp(command, "ENROLL ", 7) ||
            command[43] != ' ' || command[80] != ' ' || command[97] != ' ' ||
            strspn(command + 81, "0123456789abcdef") != 16 ||
            strspn(command + 98, "0123456789") != n - 98) continue;
        unsigned long duration_ms = strtoul(command + 98, nullptr, 10);
        if (duration_ms < 1 || duration_ms > 3600000) continue;
        // The controller ends scanning even if the capture host disappears.
        scan_seconds = (duration_ms + 999) / 1000 + 2;
        command[97] = 0;
        command[80] = 0;
        command[43] = 0;
        if (parse_selector(command + 7, enrolled[0]) &&
            parse_selector(command + 44, enrolled[1]) &&
            strcmp(enrolled[0].text, enrolled[1].text)) break;
    }
    Serial.printf("{\"type\":\"enrolled\",\"nonce\":\"%s\"}\n", command + 81);
    if (!btStart() || esp_bluedroid_init() != ESP_OK ||
        esp_bluedroid_enable() != ESP_OK ||
        esp_ble_gap_register_callback(on_gap) != ESP_OK) {
        fail("ble_init");
        return;
    }
    params.scan_type = BLE_SCAN_TYPE_PASSIVE;
    params.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
    params.scan_filter_policy = BLE_SCAN_FILTER_ALLOW_ALL;
    params.scan_interval = 160;  // 100 ms, in 0.625 ms units
    params.scan_window = 160;
    params.scan_duplicate = BLE_SCAN_DUPLICATE_DISABLE;
    if (esp_ble_gap_set_scan_params(&params) != ESP_OK) fail("scan_params");
}

void loop() {
    Row row{};
    bool ready = false;
    portENTER_CRITICAL(&lock);
    if (active && !fault) {
        int64_t now = (esp_timer_get_time() - epoch_us) / 1000;
        if (now - last_tick >= 100) {
            enqueue(now, -1, 0);
            last_tick = now;
        }
        if (count) {
            row = ring[front];
            front = (front + 1) % capacity;
            --count;
            ready = true;
        }
    }
    const char *reason = fault;
    portEXIT_CRITICAL(&lock);
    if (reason) {
        Serial.printf("{\"type\":\"fault\",\"reason\":\"%s\"}\n", reason);
        for (;;) delay(1000);
    }
    if (!ready) { delay(1); return; }
    if (row.selector < 0) {
        Serial.printf("{\"type\":\"tick\",\"seq\":%lu,\"timestamp_ms\":%lld}\n",
                      (unsigned long)sequence++, (long long)row.timestamp);
    } else {
        Serial.printf("{\"type\":\"packet\",\"seq\":%lu,\"timestamp_ms\":%lld,"
                      "\"session_id\":\"%s\",\"rssi_dbm\":%d}\n",
                      (unsigned long)sequence++, (long long)row.timestamp,
                      enrolled[row.selector].text, row.rssi);
    }
}
