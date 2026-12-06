#pragma once
#include <esp_gap_ble_api.h>
namespace remote {
bool startGatt();
void batterySample(int adc, uint32_t at);
void batteryFlag(bool low, uint32_t at);
void cancelFromUsb();
bool requested();
bool acceptRequest();
bool ownsActiveRequest();
void denyRequest();
void gapEvent(esp_gap_ble_cb_event_t event, esp_ble_gap_cb_param_t *param);
void window(unsigned endMs, unsigned targetCount, unsigned decoyCount, float targetScore,
            float decoyScore, unsigned selected, double targetMedian, double decoyMedian);
void finished(const char *reason);
}
namespace flynose { bool startControlRadio(); }
