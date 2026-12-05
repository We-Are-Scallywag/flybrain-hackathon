// Runs the production loop on synthetic GAP callbacks, stdout and stdin.
#include "../src/main.cpp"

void inject(int64_t ms, const char *hex, int rssi) {
    esp_ble_gap_cb_param_t p{};
    p.scan_rst.search_evt = ESP_GAP_SEARCH_INQ_RES_EVT;
    p.scan_rst.rssi = rssi;
    p.scan_rst.adv_data_len = strlen(hex) / 2;
    for (int i = 0; i < p.scan_rst.adv_data_len; ++i) {
        unsigned byte;
        if (sscanf(hex + 2 * i, "%2x", &byte) != 1) abort();
        p.scan_rst.ble_adv[i] = (uint8_t)byte;
    }
    clock_us = ms * 1000;
    callback(ESP_GAP_BLE_SCAN_RESULT_EVT, &p);
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    setup();
    loop();  // tick zero
    const char *target = "0201061107ffeeddccbbaa99887766554433221100";
    if (!strcmp(argv[1], "disconnect")) { usleep(50000); return 0; }
    if (!strcmp(argv[1], "overflow")) {
        for (unsigned i = 0; i <= capacity; ++i) inject(i + 1, target, -50);
        loop();
    } else if (!strcmp(argv[1], "gap")) {
        ++sequence;  // Simulate a lost USB frame on the wire.
    } else if (!strcmp(argv[1], "stall")) {
        sleep(4);
        return 0;
    }
    inject(5, "1107aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", -10);  // unrelated UUID
    inject(6, "11ffffeeddccbbaa99887766554433221100", -10);  // manufacturer data
    inject(7, "1107ffeedd", -10);  // truncated service
    inject(8, target, 127);  // no RSSI available
    inject(10, target, -54);
    inject(10, target, -52);  // repeated identical advertisement
    inject(99, "1106ffeeddccbbaa998877665544332211ff", -63);  // decoy, partial list
    clock_us = 100000;
    for (int i = 0; i < 4; ++i) loop();
    clock_us = 200000;
    loop();  // entire window without reports
    usleep(200000);
}
