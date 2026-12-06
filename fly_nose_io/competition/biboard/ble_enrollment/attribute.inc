// Included inside the BLE transport's namespace. Callbacks execute on Bluedroid's GATT task.
scentpair::Transaction stagedPair;

esp_gatt_status_t writeEnrollment(const esp_ble_gatts_cb_param_t::gatts_write_evt_param& req) {
    if (req.conn_id != connection) return ESP_GATT_WRITE_NOT_PERMIT;
    if (req.is_prep || req.offset || !req.need_rsp || req.len != 17) {
        stagedPair.reset();
        return ESP_GATT_INVALID_PDU;
    }
    portENTER_CRITICAL(&lock);
    bool idle = status.state == State::idle;
#ifdef FLYNOSE_BLE_MOTION
    idle = idle && !motionlink::owns();
#endif
    portEXIT_CRITICAL(&lock);
    if (!idle) {
        stagedPair.reset();
        return ESP_GATT_WRONG_STATE;
    }
    const auto *info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
    if (!info) return ESP_GATT_ERR_UNLIKELY;
    auto hash = [info](const uint8_t *p, size_t n, uint8_t *out) {
        return mbedtls_md(info, p, n, out) == 0;
    };
    auto hmac = [info](const uint8_t *p, size_t n, uint8_t *out) {
        return mbedtls_md_hmac(info, controlSecret, sizeof(controlSecret), p, n, out) == 0;
    };
    scentpair::Pair pair;
    switch (stagedPair.write(req.value, req.len, challenge, pair, hmac, hash)) {
    case scentpair::Result::staged: return ESP_GATT_OK;
    case scentpair::Result::invalid: return ESP_GATT_INVALID_PDU;
    case scentpair::Result::unauthenticated: return ESP_GATT_INSUF_AUTHORIZATION;
    case scentpair::Result::cryptoError: return ESP_GATT_ERR_UNLIKELY;
    case scentpair::Result::verified:
        if (!flynose::installPair(pair)) return ESP_GATT_WRONG_STATE;
        esp_fill_random(challenge, sizeof(challenge));
        authenticated = true;
        return ESP_GATT_OK;
    }
    return ESP_GATT_ERR_UNLIKELY;
}
