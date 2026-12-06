#include "fly_nose.h"
#include "gate.h"
#include "session.h"
// Optimize the sparse rate updates specifically. Floating point reassociation,
// approximations and contraction stay off; the runtime known-vector self-test
// executes these same functions before the receiver can issue a decision.
#pragma GCC push_options
#pragma GCC optimize("O2","no-fast-math","fp-contract=off")
#include "follow.h"
#include "contact.h"
#pragma GCC pop_options

#include <Arduino.h>
#include <esp_bt.h>
#include <esp32-hal-bt.h>
#include <esp_bt_main.h>
#include <esp_gap_ble_api.h>
#include <esp_timer.h>
#include <new>

namespace flynose {
namespace {
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
Gate gate;
FreshPair recent;
FollowGate followGate;
ContactGate contactGate;
Selector ids[2];
fly::Queue fifo;
fly::Window window;
int64_t epochMs = -1;
const char *fault = nullptr;

int64_t nowMs() { return esp_timer_get_time() / 1000; }

bool running() {
    portENTER_CRITICAL(&mux);
    bool live = gate.running(nowMs());
    portEXIT_CRITICAL(&mux);
    return live;
}

void failLocked(const char *reason) {
    if (!fault) fault = reason;
    gate.stop();
}

void fail(const char *reason) {
    portENTER_CRITICAL(&mux);
    failLocked(reason);
    portEXIT_CRITICAL(&mux);
}

void gap(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *p) {
    if (!running()) return;
    if (event == ESP_GAP_BLE_SCAN_PARAM_SET_COMPLETE_EVT) {
        if (p->scan_param_cmpl.status != ESP_BT_STATUS_SUCCESS ||
            esp_ble_gap_start_scanning(60) != ESP_OK)
            fail("scan_config");
    } else if (event == ESP_GAP_BLE_SCAN_START_COMPLETE_EVT) {
        portENTER_CRITICAL(&mux);
        if (p->scan_start_cmpl.status == ESP_BT_STATUS_SUCCESS)
            epochMs = nowMs();
        else
            failLocked("scan_start");
        portEXIT_CRITICAL(&mux);
    } else if (event == ESP_GAP_BLE_SCAN_RESULT_EVT) {
        const auto &r = p->scan_rst;
        if (r.search_evt == ESP_GAP_SEARCH_INQ_CMPL_EVT ||
            r.search_evt == ESP_GAP_SEARCH_INQ_DISCARD_NUM_EVT) {
            fail("scan_ended");
            return;
        }
        if (r.search_evt != ESP_GAP_SEARCH_INQ_RES_EVT) return;
        int role = fly::selectAdvertisement(r.ble_adv, r.adv_data_len, r.rssi, ids);
        if (role < 0) return;
        portENTER_CRITICAL(&mux);
        auto now = nowMs();
        if (epochMs >= 0 && gate.running(now)) {
            recent.push(role, now, r.rssi);
            if (!fifo.push(now - epochMs, role, r.rssi)) failLocked("queue_overflow");
        }
        portEXIT_CRITICAL(&mux);
    } else if (event == ESP_GAP_BLE_SCAN_STOP_COMPLETE_EVT) {
        fail("scan_stopped");
    }
}

bool startRadio() {
    // This image must give exclusive ownership of GAP to this module. OpenCat's
    // BLE server and BLE client must both be disabled by the build.
    // Reference Arduino's BT HAL so its strong classic-ESP32 btInUse() keeps
    // BT RAM reserved during Arduino startup, before OpenCat receives the arm.
    if (btStarted() || esp_bt_controller_get_status() != ESP_BT_CONTROLLER_STATUS_IDLE ||
        esp_bluedroid_get_status() != ESP_BLUEDROID_STATUS_UNINITIALIZED) return false;
    esp_bt_controller_config_t cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
    cfg.mode = ESP_BT_MODE_BLE;
    if (esp_bt_controller_mem_release(ESP_BT_MODE_CLASSIC_BT) != ESP_OK ||
        esp_bt_controller_init(&cfg) != ESP_OK ||
        esp_bt_controller_enable(ESP_BT_MODE_BLE) != ESP_OK ||
        esp_bluedroid_init() != ESP_OK || esp_bluedroid_enable() != ESP_OK) return false;
    static esp_ble_scan_params_t params{};
    params.scan_type = BLE_SCAN_TYPE_PASSIVE;
    params.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
    params.scan_filter_policy = BLE_SCAN_FILTER_ALLOW_ALL;
    params.scan_interval = 160;
    params.scan_window = 160;
    params.scan_duplicate = BLE_SCAN_DUPLICATE_DISABLE;
    return esp_ble_gap_register_callback(gap) == ESP_OK &&
           esp_ble_gap_set_scan_params(&params) == ESP_OK;
}

void scan(fly::Responder &model) {
    while (running()) {
        // Keep OpenCat's command/IMU loop independent of inference.
        vTaskDelay(1);
        portENTER_CRITICAL(&mux);
        const int64_t epoch = epochMs;
        const auto ready = epoch < 0 ? fly::Close::waiting : fifo.close(nowMs() - epoch, window);
        if (ready == fly::Close::overrun) failLocked("window_overrun");
        portEXIT_CRITICAL(&mux);
        if (ready != fly::Close::ready) continue;
        const auto start = esp_timer_get_time();
        auto d = model.evaluate(window, enrollment::targetChannels, enrollment::decoyChannels);
        const auto cost = esp_timer_get_time() - start;
        const auto contactPair = pairedReportMs(window, d, epoch, true);
        const auto paired = d.levels[0] >= nearRssiDbm ? -1 : contactPair;
        portENTER_CRITICAL(&mux);
        bool accepted = gate.publish(nowMs(), epoch + window.end,
                                     d.selected == fly::Selection::target, paired);
        if (accepted) {
            followGate.observe(epoch + window.end, d);
            contactGate.observe(epoch + window.end, d, contactPair);
        }
        else if (!fault) failLocked("expired");
        portEXIT_CRITICAL(&mux);
        if (!accepted) {
            Serial.printf("FN rejected end=%u compute_us=%lu lag_ms=%lld\n",
                          window.end, (unsigned long)cost, nowMs() - epoch - window.end);
            break;
        }
        const char *names[] = {"none", "teaching", "target", "decoy", "tie"};
        // UART logging stays on this worker after gate publication. A saturated
        // queue or late next window prevents any fresh cue from being issued.
        for (unsigned i = 0; i < window.size; ++i) {
            const auto &packet = window.raw[i];
            Serial.printf("FN packet=%lu,%u,%d\n", (unsigned long)packet.ms,
                          unsigned(packet.id), int(packet.rssi));
        }
        Serial.printf("FN window=%u counts=%u,%u scores=%.4f,%.4f selected=%s us=%lu\n",
            window.end, d.counts[0], d.counts[1], d.scores[0], d.scores[1],
            names[unsigned(d.selected)], (unsigned long)cost);
    }
}

void worker(void *) {
    // Keep the large circuit buffers off the OpenCat task's stack. Free them at
    // the end of the single explicitly armed session.
    auto *model = new (std::nothrow) fly::Responder{};
    bool started = false;
    if (!model) fail("model_alloc");
    else if (!parse_selector(enrollment::target, ids[0]) ||
             !parse_selector(enrollment::decoy, ids[1]) ||
             !strcmp(ids[0].text, ids[1].text)) fail("enrollment");
    else if (!model->selfTest()) fail("self_test");
    else if (running()) {
        started = startRadio();
        if (!started) fail("radio_init");
        else {
            Serial.printf("FN interval_ms=%u\n", intervalMs);
            Serial.printf("FN ready target=%s control=%s\n", ids[0].text, ids[1].text);
            scan(*model);
        }
    }
    portENTER_CRITICAL(&mux);
    gate.stop();
    const char *why = fault ? fault : "session_ended";
    portEXIT_CRITICAL(&mux);
    if (started) esp_ble_gap_stop_scanning();
    delete model;
    Serial.printf("FN ended=%s\n", why);
    vTaskDelete(nullptr);
}
}

bool arm() {
    portENTER_CRITICAL(&mux);
    bool ok = gate.arm(nowMs());
    portEXIT_CRITICAL(&mux);
    if (!ok) return false;
    if (xTaskCreatePinnedToCore(worker, "fly-nose", 6144, nullptr, 1, nullptr, 0) != pdPASS) {
        fail("task_alloc");
        return false;
    }
    return true;
}

void stop() {
    portENTER_CRITICAL(&mux);
    gate.stop();
    portEXIT_CRITICAL(&mux);
}

const char *contactName(Contact s) {
    const char *const names[]={"wait","advance","slow","loss","decoy","stale","expired"};
    return names[static_cast<unsigned>(s)];
}

Contact contactState() {
    portENTER_CRITICAL(&mux);
    const auto now=nowMs();
    const Contact s=contactGate.poll(now, gate.running(now),
                                     recent.contactRadio(now, contactGate.waiting()));
    portEXIT_CRITICAL(&mux);
    return s;
}

const char *followName(Follow s) {
    const char *const names[] = {"wait","advance","pause_near","near","loss","decoy","stale","expired"};
    return names[static_cast<unsigned>(s)];
}

Follow followState() {
    portENTER_CRITICAL(&mux);
    const auto now = nowMs();
    Follow result = followGate.poll(now, gate.running(now),
                                    gate.trailEligible(now) && recent.eligible(now),
                                    recent.followRadio(now));
    portEXIT_CRITICAL(&mux);
    return result;
}

bool trailEligible() {
    portENTER_CRITICAL(&mux);
    const auto now = nowMs();
    bool eligible = gate.trailEligible(now) && recent.eligible(now);
    portEXIT_CRITICAL(&mux);
    return eligible;
}

Cue poll() {
    portENTER_CRITICAL(&mux);
    Cue cue = gate.poll(nowMs());
    portEXIT_CRITICAL(&mux);
    return cue;
}
}
