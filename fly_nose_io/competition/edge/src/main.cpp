// Diagnostic scanner plus circuit only. No UART-to-Bittle, GPIO servo or gait output.
#include "session.h"
#include "window.h"
#include <Arduino.h>
#include <cstdarg>
#include <esp32-hal-bt.h>
#include <esp_bt_main.h>
#include <esp_gap_ble_api.h>
#include <esp_heap_caps.h>
#include <esp_timer.h>

namespace {
Selector ids[2];
fly::Queue fifo;
fly::Window window;
fly::Responder responder;
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
int64_t epoch = 0;
bool scanning = false;
const char *fault = nullptr;
esp_ble_scan_params_t params{};
unsigned diagnosticDrops = 0;

void report(const char *format, ...) {
    char line[320];
    va_list args;
    va_start(args, format);
    int n = vsnprintf(line, sizeof(line), format, args);
    va_end(args);
    // USB is optional. Skip output when it cannot fit, including battery-only operation.
    if (n <= 0 || n >= int(sizeof(line)) || !Serial || Serial.availableForWrite() < n) {
        ++diagnosticDrops;
        return;
    }
    Serial.write(reinterpret_cast<const uint8_t *>(line), n);
}

void fail(const char *why) {
    portENTER_CRITICAL(&mux);
    if (!fault)
        fault = why;
    portEXIT_CRITICAL(&mux);
}

void gap(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *p) {
    if (event == ESP_GAP_BLE_SCAN_PARAM_SET_COMPLETE_EVT) {
        if (p->scan_param_cmpl.status != ESP_BT_STATUS_SUCCESS ||
            esp_ble_gap_start_scanning(120) != ESP_OK)
            fail("scan_config");
    } else if (event == ESP_GAP_BLE_SCAN_START_COMPLETE_EVT) {
        if (p->scan_start_cmpl.status != ESP_BT_STATUS_SUCCESS) {
            fail("scan_start");
            return;
        }
        portENTER_CRITICAL(&mux);
        epoch = esp_timer_get_time();
        scanning = true;
        portEXIT_CRITICAL(&mux);
    } else if (event == ESP_GAP_BLE_SCAN_RESULT_EVT) {
        const auto &r = p->scan_rst;
        if (r.search_evt == ESP_GAP_SEARCH_INQ_CMPL_EVT ||
            r.search_evt == ESP_GAP_SEARCH_INQ_DISCARD_NUM_EVT) {
            fail("scan_ended_or_discarded");
            return;
        }
        if (r.search_evt != ESP_GAP_SEARCH_INQ_RES_EVT)
            return;
        int role = fly::selectAdvertisement(r.ble_adv, r.adv_data_len, r.rssi, ids);
        if (role < 0)
            return;
        portENTER_CRITICAL(&mux);
        if (scanning && !fault && !fifo.push((esp_timer_get_time() - epoch) / 1000, role, r.rssi))
            fault = "queue_overflow";
        portEXIT_CRITICAL(&mux);
    } else if (event == ESP_GAP_BLE_SCAN_STOP_COMPLETE_EVT) {
        fail("scan_stopped");
    }
}
} // namespace

void setup() {
    pinMode(LED_BUILTIN, OUTPUT);
    digitalWrite(LED_BUILTIN, HIGH);
    Serial.setTxBufferSize(2048);
    Serial.setTxTimeoutMs(0);
    Serial.begin(115200);
    if (!parse_selector(enrollment::target, ids[0]) || !parse_selector(enrollment::decoy, ids[1]) ||
        !strcmp(ids[0].text, ids[1].text)) {
        fail("invalid_enrollment");
        return;
    }
    if (!responder.selfTest()) {
        fail("model_self_test");
        return;
    }
    if (!btStart() || esp_bluedroid_init() != ESP_OK || esp_bluedroid_enable() != ESP_OK ||
        esp_ble_gap_register_callback(gap) != ESP_OK) {
        fail("ble_init");
        return;
    }
    params.scan_type = BLE_SCAN_TYPE_PASSIVE;
    params.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
    params.scan_filter_policy = BLE_SCAN_FILTER_ALLOW_ALL;
    params.scan_interval = 160;
    params.scan_window = 160;
    params.scan_duplicate = BLE_SCAN_DUPLICATE_DISABLE;
    if (esp_ble_gap_set_scan_params(&params) != ESP_OK)
        fail("scan_params");
}

void loop() {
    portENTER_CRITICAL(&mux);
    auto status = fly::Close::waiting;
    if (scanning && !fault)
        status = fifo.close((esp_timer_get_time() - epoch) / 1000, window);
    if (status == fly::Close::overrun)
        fault = "missed_window";
    const char *why = fault;
    portEXIT_CRITICAL(&mux);
    if (why) {
        digitalWrite(LED_BUILTIN, HIGH);
        report("{\"type\":\"fault\",\"intent\":\"stop\",\"reason\":\"%s\"}\n", why);
        delay(1000);
        return;
    }
    if (status != fly::Close::ready) {
        delay(1);
        return;
    }
    digitalWrite(LED_BUILTIN, HIGH);
    auto start = esp_timer_get_time();
    auto d = responder.evaluate(window, enrollment::targetChannels, enrollment::decoyChannels);
    auto elapsed = esp_timer_get_time() - start;
    for (unsigned i = 0; i < window.size; ++i) {
        const auto &p = window.raw[i];
        report("{\"type\":\"packet\",\"ms\":%lu,\"role\":%u,\"rssi_dbm\":%d}\n",
               (unsigned long)p.ms, unsigned(p.id), int(p.rssi));
    }
    portENTER_CRITICAL(&mux);
    if ((esp_timer_get_time() - epoch) / 1000 >= window.end + fly::windowMs)
        fault = "inference_overrun";
    why = fault;
    portEXIT_CRITICAL(&mux);
    if (why)
        return; // No decision is emitted after a stale window or a scan fault.
    digitalWrite(LED_BUILTIN, d.forward ? LOW : HIGH);
    char medians[2][10] = {"null", "null"};
    for (unsigned i = 0; i < 2; ++i) {
        if (d.counts[i])
            snprintf(medians[i], sizeof(medians[i]), "%.1f", d.levels[i]);
    }
    const char *selected[] = {"none", "teaching", "target", "decoy", "tie"};
    report("{\"type\":\"diagnostic\",\"end_ms\":%lu,\"counts\":[%u,%u],\"medians_dbm\":[%s,%s],"
           "\"scores\":[%.4f,%.4f],"
           "\"selected\":\"%s\",\"intent\":\"%s\",\"compute_us\":%lld,\"heap_min\":%u,\"usb_"
           "drops\":%u}\n",
           (unsigned long)window.end, d.counts[0], d.counts[1], medians[0], medians[1], d.scores[0],
           d.scores[1], selected[unsigned(d.selected)], d.forward ? "forward" : "stop",
           (long long)elapsed,
           (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
           diagnosticDrops);
}
