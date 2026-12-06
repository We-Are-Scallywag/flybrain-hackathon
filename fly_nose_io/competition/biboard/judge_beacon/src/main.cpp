#include "advertisement.h"
#include <Arduino.h>
#include <atomic>
#include <esp32-hal-bt.h>
#include <esp_bt_main.h>
#include <esp_gap_ble_api.h>

namespace {
constexpr unsigned role = FLYNOSE_BEACON_ROLE;
static_assert(role <= 1, "select the target or decoy image");
uint8_t packet[21];
esp_ble_adv_params_t params{};
enum State { configuring, active, failed };
std::atomic<State> state{configuring};

void gapEvent(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *data) {
    if (event == ESP_GAP_BLE_ADV_DATA_RAW_SET_COMPLETE_EVT) {
        if (data->adv_data_raw_cmpl.status != ESP_BT_STATUS_SUCCESS ||
            esp_ble_gap_start_advertising(&params) != ESP_OK) state.store(failed);
    } else if (event == ESP_GAP_BLE_ADV_START_COMPLETE_EVT) {
        state.store(data->adv_start_cmpl.status == ESP_BT_STATUS_SUCCESS ? active : failed);
    } else if (event == ESP_GAP_BLE_ADV_STOP_COMPLETE_EVT) {
        state.store(failed);
    }
}
}

void setup() {
    Serial.begin(115200);
    params.adv_int_min = 128;  // 80 ms, in 0.625 ms units
    params.adv_int_max = 160;  // 100 ms
    params.adv_type = ADV_TYPE_NONCONN_IND;
    params.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
    params.channel_map = ADV_CHNL_ALL;
    params.adv_filter_policy = ADV_FILTER_ALLOW_SCAN_ANY_CON_ANY;
    if (!beacon::payload(role, packet) || !btStart() || esp_bluedroid_init() != ESP_OK ||
        esp_bluedroid_enable() != ESP_OK || esp_ble_gap_register_callback(gapEvent) != ESP_OK ||
        esp_ble_gap_config_adv_data_raw(packet, sizeof(packet)) != ESP_OK) state.store(failed);
}

void loop() {
    const char *const labels[] = {"configuring", "advertising", "failed"};
    if (Serial) Serial.printf("Fly Nose beacon %s role=%s service=%s\n",
        labels[state.load()], role == 0 ? "target" : "decoy", beacon::sessions[role]);
    delay(2000);
}
