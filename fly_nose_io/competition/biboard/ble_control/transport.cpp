#include "transport.h"
#include "protocol.h"
#include "power.h"
#ifdef FLYNOSE_BLE_MOTION
#include "motion_link.h"
#endif
#include "control_secret.h"
#include "module/fly_nose.h"
#include <Arduino.h>
#include <esp_gatts_api.h>
#include <esp_system.h>
#include <mbedtls/md.h>
#include <cmath>

namespace remote {
namespace {
enum Attr { service, statusDecl, statusVal, challengeDecl, challengeVal, commandDecl, commandVal, powerDecl, powerVal, attrCount };
uint16_t handles[attrCount]{}, connection = 0xffff;
uint8_t challenge[16]{};
bool authenticated = false;
portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
Status status;
Power power;
// IDF accepts UUID octets in little-endian order.
#define FN_UUID(id) {1,0,224,23,91,241,173,186,142,74,225,49,id,196,86,118}
uint8_t serviceUuid[] = FN_UUID(0), statusUuid[] = FN_UUID(1),
        challengeUuid[] = FN_UUID(2), commandUuid[] = FN_UUID(3), powerUuid[] = FN_UUID(4);
uint16_t primary = ESP_GATT_UUID_PRI_SERVICE, decl = ESP_GATT_UUID_CHAR_DECLARE;
uint8_t readProp = ESP_GATT_CHAR_PROP_BIT_READ, writeProp = ESP_GATT_CHAR_PROP_BIT_WRITE;
uint8_t empty[20]{};
#define DECL(prop) {{ESP_GATT_AUTO_RSP}, {2,(uint8_t*)&decl, ESP_GATT_PERM_READ,1,1,&prop}}
#define VALUE(uuid,perm,len) {{ESP_GATT_RSP_BY_APP},{16,uuid,perm,len,len,empty}}
esp_gatts_attr_db_t database[] = {
    {{ESP_GATT_AUTO_RSP},{2,(uint8_t*)&primary,ESP_GATT_PERM_READ,16,16,serviceUuid}},
    DECL(readProp), VALUE(statusUuid,ESP_GATT_PERM_READ,20),
    DECL(readProp), VALUE(challengeUuid,ESP_GATT_PERM_READ,16),
    DECL(writeProp), VALUE(commandUuid,ESP_GATT_PERM_WRITE,17),
    DECL(readProp), VALUE(powerUuid,ESP_GATT_PERM_READ,12)
};
static_assert(sizeof(database)/sizeof(*database) == attrCount, "handle order");
esp_ble_adv_params_t advertisement{};
uint8_t ad[21]{2,ESP_BLE_AD_TYPE_FLAG,0x06,17,ESP_BLE_AD_TYPE_128SRV_CMPL};

void sendReply(esp_gatt_if_t interface, uint16_t id, uint32_t transaction, esp_gatt_status_t code,
               esp_gatt_rsp_t *rsp = nullptr) {
    if (esp_ble_gatts_send_response(interface, id, transaction, code, rsp) != ESP_OK)
        Serial.println("FN GATT response failed");
}

esp_gatt_status_t writeCommand(const esp_ble_gatts_cb_param_t::gatts_write_evt_param &req) {
    if (req.conn_id != connection || req.handle != handles[commandVal]) return ESP_GATT_WRITE_NOT_PERMIT;
    if (req.is_prep || req.offset || req.len != 17 || !req.need_rsp) return ESP_GATT_INVALID_PDU;
    uint8_t payload[28] = {'F','l','y','N','o','s','e','B','L','E','1'};
    memcpy(payload + 11, challenge, sizeof(challenge));
    payload[27] = req.value[0];
    uint8_t digest[32]{};
    const auto *info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
    if (!info || mbedtls_md_hmac(info, controlSecret, sizeof(controlSecret), payload, sizeof(payload), digest))
        return ESP_GATT_ERR_UNLIKELY;
    const bool start = req.value[0] == uint8_t(Op::sniff);
    portENTER_CRITICAL(&lock);
    Result result;
#ifdef FLYNOSE_BLE_MOTION
    const uint8_t op = req.value[0];
    if (op >= 3 && op <= 11) {
        if (!tagMatches(req.value + 1, digest)) result = Result::unauthorized;
        else result = status.state == State::idle && motionlink::submit(op, millis()) ? Result::ok : Result::busy;
    } else if (motionlink::owns()) {
        if (!tagMatches(req.value + 1, digest)) result = Result::unauthorized;
        else if (op == uint8_t(Op::stop)) { motionlink::invalidate(); result = Result::ok; }
        else result = Result::busy;
    } else
#endif
    {
        result = validate(req.value, req.len, digest, status.state, req.is_prep, req.offset, req.need_rsp);
        if (result == Result::ok) status.state = start ? State::requested : State::stopped;
    }
    portEXIT_CRITICAL(&lock);
    if (result == Result::invalid) return ESP_GATT_INVALID_PDU;
    if (result == Result::unauthorized) return ESP_GATT_INSUF_AUTHORIZATION;
    if (result == Result::busy) { esp_fill_random(challenge, sizeof(challenge)); return ESP_GATT_WRONG_STATE; }
    esp_fill_random(challenge, sizeof(challenge)); // single use for every accepted request
    authenticated = true;
    return ESP_GATT_OK;
}

void gatt(esp_gatts_cb_event_t event, esp_gatt_if_t interface, esp_ble_gatts_cb_param_t *p) {
    switch (event) {
    case ESP_GATTS_REG_EVT:
        if (p->reg.status == ESP_GATT_OK)
            esp_ble_gatts_create_attr_tab(database, interface, attrCount, 0);
        break;
    case ESP_GATTS_CREAT_ATTR_TAB_EVT:
        if (p->add_attr_tab.status == ESP_GATT_OK && p->add_attr_tab.num_handle == attrCount) {
            memcpy(handles, p->add_attr_tab.handles, sizeof(handles));
            esp_ble_gatts_start_service(handles[service]);
        }
        break;
    case ESP_GATTS_START_EVT:
        if (p->start.status == ESP_GATT_OK)
            esp_ble_gap_config_adv_data_raw(ad, sizeof(ad));
        break;
    case ESP_GATTS_CONNECT_EVT:
        if (connection != 0xffff) {
            esp_ble_gatts_close(interface, p->connect.conn_id);
            break;
        }
#ifdef FLYNOSE_BLE_MOTION
        motionlink::invalidate();
#endif
        connection = p->connect.conn_id;
        authenticated = false;
        esp_fill_random(challenge, sizeof(challenge));
        break;
    case ESP_GATTS_DISCONNECT_EVT:
        if (p->disconnect.conn_id == connection) {
#ifdef FLYNOSE_BLE_MOTION
            motionlink::invalidate();
#endif
            connection = 0xffff;
            authenticated = false;
            memset(challenge, 0, sizeof(challenge));
            portENTER_CRITICAL(&lock);
            status.disconnect();
            portEXIT_CRITICAL(&lock);
            esp_ble_gap_start_advertising(&advertisement);
        }
        break;
    case ESP_GATTS_READ_EVT: {
        const auto &r = p->read;
        if (r.handle != handles[challengeVal] && r.handle != handles[statusVal] && r.handle != handles[powerVal]) break;
        esp_gatt_rsp_t rsp{};
        rsp.attr_value.handle = r.handle;
        esp_gatt_status_t result = ESP_GATT_OK;
        if (r.conn_id != connection) result = ESP_GATT_READ_NOT_PERMIT;
        else if (r.offset) result = ESP_GATT_INVALID_OFFSET;
        else if (r.handle == handles[challengeVal]) {
            memcpy(rsp.attr_value.value, challenge, sizeof(challenge));
            rsp.attr_value.len = sizeof(challenge);
        } else if (r.handle == handles[powerVal]) {
            portENTER_CRITICAL(&lock);
            power.encode(rsp.attr_value.value, millis());
            portEXIT_CRITICAL(&lock);
            rsp.attr_value.len = 12;
        } else {
            portENTER_CRITICAL(&lock);
            status.encode(rsp.attr_value.value, authenticated);
#ifdef FLYNOSE_BLE_MOTION
            if (authenticated && status.state == State::idle && motionlink::owns()) {
                rsp.attr_value.value[1] = 7; // explicitly identifies the motion variant's overlay
                rsp.attr_value.value[2] = motionlink::phaseCode();
                rsp.attr_value.value[3] = motionlink::lastOutcome();
                motionlink::encodeWindow(rsp.attr_value.value);
            }
#endif
            portEXIT_CRITICAL(&lock);
            rsp.attr_value.len = 20;
        }
        sendReply(interface,r.conn_id,r.trans_id,result,result == ESP_GATT_OK ? &rsp : nullptr);
        break;
    }
    case ESP_GATTS_WRITE_EVT: {
        const auto &w = p->write;
        if (w.handle != handles[commandVal]) break;
        auto result = writeCommand(w);
        if (w.need_rsp) sendReply(interface,w.conn_id,w.trans_id,result);
        break;
    }
    case ESP_GATTS_EXEC_WRITE_EVT:
        sendReply(interface,p->exec_write.conn_id,p->exec_write.trans_id,ESP_GATT_REQ_NOT_SUPPORTED);
        break;
    default: break;
    }
}
} // namespace

void batterySample(int adc, uint32_t at) {
    portENTER_CRITICAL(&lock); power.sample(adc,at); portEXIT_CRITICAL(&lock);
}
void batteryFlag(bool low, uint32_t at) {
    portENTER_CRITICAL(&lock); power.flag(low,at); portEXIT_CRITICAL(&lock);
}
void cancelFromUsb() {
    portENTER_CRITICAL(&lock);
    if (status.state == State::running) status.state = State::stopped;
    portEXIT_CRITICAL(&lock);
}
bool requested() {
    portENTER_CRITICAL(&lock);
    bool pending = status.state == State::requested;
    portEXIT_CRITICAL(&lock);
    return pending;
}

bool acceptRequest() {
    portENTER_CRITICAL(&lock);
    const bool ok = status.accept();
    portEXIT_CRITICAL(&lock);
    return ok;
}

void denyRequest() {
    portENTER_CRITICAL(&lock);
    if (status.state == State::requested) {
        status.state = State::fault;
        status.reason = 14;
    }
    portEXIT_CRITICAL(&lock);
}

bool ownsActiveRequest() {
    portENTER_CRITICAL(&lock);
    const bool active = status.state == State::running;
    portEXIT_CRITICAL(&lock);
    return active;
}

bool startGatt() {
    memcpy(ad+5, serviceUuid, sizeof(serviceUuid));
    advertisement.adv_int_min = 0x60;
    advertisement.adv_int_max = 0x80;
    advertisement.adv_type = ADV_TYPE_IND;
    advertisement.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
    advertisement.channel_map = ADV_CHNL_ALL;
    advertisement.adv_filter_policy = ADV_FILTER_ALLOW_SCAN_ANY_CON_ANY;
    return esp_ble_gatts_register_callback(gatt) == ESP_OK &&
           esp_ble_gatts_app_register(0x51) == ESP_OK;
}

void gapEvent(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *p) {
    if (event == ESP_GAP_BLE_ADV_DATA_RAW_SET_COMPLETE_EVT && p->adv_data_raw_cmpl.status == ESP_BT_STATUS_SUCCESS)
        esp_ble_gap_start_advertising(&advertisement);
    if (event == ESP_GAP_BLE_ADV_START_COMPLETE_EVT)
        Serial.printf("FN GATT advertising status=%u\n", p->adv_start_cmpl.status);
}

void window(unsigned endMs, unsigned targetCount, unsigned decoyCount, float targetScore,
            float decoyScore, unsigned selected, double targetMedian, double decoyMedian) {
#ifdef FLYNOSE_BLE_MOTION
    motionlink::window(endMs,targetCount,decoyCount,selected,targetScore,decoyScore);
#endif
    const auto quantize = [](float f) { return uint16_t(fmaxf(0, fminf(1, f)) * 10000 + .5f); };
    uint16_t scores[2] = {quantize(targetScore), quantize(decoyScore)};
    portENTER_CRITICAL(&lock);
    if (status.state == State::running) {
        status.endMs = endMs;
        status.medianHalfDbm[0] = targetCount ? int16_t(lround(targetMedian * 2)) : INT16_MIN;
        status.medianHalfDbm[1] = decoyCount ? int16_t(lround(decoyMedian * 2)) : INT16_MIN;
        status.counts[0] = targetCount; status.counts[1] = decoyCount;
        status.scores[0] = scores[0]; status.scores[1] = scores[1];
        status.selection = selected;
    }
    portEXIT_CRITICAL(&lock);
}

void finished(const char *reason) {
    const auto code = finishReason(reason);
    portENTER_CRITICAL(&lock);
    if (status.state == State::running) {
        status.state = code <= 2 ? State::complete : State::fault;
        status.reason = code;
    }
    portEXIT_CRITICAL(&lock);
}
}
