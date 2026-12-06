# Signed iPhone 16 session at the Spark receiver

**Selector correction.** Brian confirmed that his active session uses `69f6aee6-9264-4773-b277-e8c8d79f6db5`. The 14:02 Pacific scan below and the earlier 12 s scan used `69f6aee6-9264-4773-b227-e8c8d79f6db5`, a transcription error. Their negative results apply only to that incorrect UUID. They provide no evidence about reception of the signed phone.

## Corrected B277 session

**The Spark received the enrolled service UUID 27 times in 28 seconds.** On December 5 at 14:04:46–14:05:14 Pacific, every matching raw HCI report contained the exact B277 UUID in an AD type 0x07 complete 128-bit service UUID list. The first match arrived at 531 ms. Its RSSI was −56 dBm. Across all 27, median RSSI was −56 dBm with a range of −73 to −55 dBm. The last match was at 27,317 ms. The capture confirms reception of the service UUID reported for Brian’s signed foreground iPhone 16 session. The scan did not measure the phone’s distance, direction or motion. [Corrected hardware receipt](physical-hci0-b277.jsonl).

| View at the Spark | All reports | B277 matches |
|---|---:|---:|
| Complete HCI non-scan-response advertising | 2,041 | 27 |
| Complete HCI scan responses | 473 | 0 |
| BlueZ merged callbacks with an explicit matching service UUID | Filtered to B277 | 7 |

The 27 enrolled reports occupied 27 of 56 half-second windows. The remaining 29 windows contained missing data. The median gap between successive raw matches was 873 ms and the longest was 2,060 ms. That matters for the live controller: after teaching, its first empty target window ends the trial. The data supply a receiver-side observation rate of 0.96 matching reports/s in this interval; BlueZ callbacks can repeat the same advertisement and are excluded from that rate. A separate scanner on the same adapter ran concurrently. These recordings share a receiver and cannot be counted as independent radio trials. Corrected receipt SHA-256 is `227f2de56487face9f96a89d9a02b64b4e404ad6410dc74011cb0e9814b72cef`.

## Earlier wrong-selector scan

**No B227 match was received.** From 14:02:33 to 14:03:01 Pacific on December 5, 2026, the physical `hci0` USB adapter delivered 2,435 valid LE Extended Advertising Report events in a 28.000 s sample. The distance from that phone to the Spark antenna was unconfirmed. The observation cannot distinguish physical separation, foreground advertising state, RF loss or absence of a particular advertised field. There is no phone RSSI, distance or search result in this sample. [Original two-line hardware receipt](physical-hci0.jsonl).

| View at this receiver | Reports from all advertisers | Enrolled matches |
|---|---:|---:|
| Complete HCI reports with scan-response flag clear | 2,008 | 0 |
| Complete HCI scan-response reports | 427 | 0 |
| BlueZ merged callbacks with explicit enrolled service in the UUID list | Filtered to this UUID | 0 |

The initial 12 s production capture contained 121 heartbeats and zero enrolled packets. The production reducer excludes scan responses. This separate study retains complete scan-response matches under a distinct label and asks BlueZ for callbacks for the enrolled UUID. All counts above refer to the second, 28 s interval. [Earlier production capture](../evidence/physical-signed-iphone16-initial.jsonl) · [Production parser](../capture.py).

## Reading the evidence

The HCI parser checks full event and report lengths, extended data status, event subtype, and every AD element length before admitting a selector. It accepts only an exact 128-bit UUID in an incomplete or complete service UUID list (AD types 0x06, 0x07) in Bluetooth wire byte order. UUID-like bytes in a name, service-data value or manufacturer data do not qualify. The physical receipt's original field `extended_primary` meant “extended HCI report with scan-response bit clear.” HCI can assemble advertising data across physical channels. The decoder now names this same condition `extended_non_scan_response`; the captured bytes remain unchanged. These counts do not measure primary-channel vs auxiliary-channel PDUs. [Bluetooth HCI advertising-report definitions](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-62/out/en/host-controller-interface/host-controller-interface-functional-specification.html) · [Service UUID AD data types](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/CSS_v12/out/en/supplement-to-the-bluetooth-core-specification/data-types-specification.html).

For the merged view, Bleak 3.1.0 reads BlueZ's device-level UUID list when a discovery update arrives. The diagnostic requires the enrolled UUID to be explicitly present and records only enrolled-service status and RSSI for such callbacks. BlueZ can merge or cache fields across packets. A callback does not identify which on-air packet supplied that field. Controller and BlueZ filtering can suppress duplicates. Adding the two views together would double-count, and neither view yields transmitted packet rate. A UUID is a session selector. [Bleak Linux scanner implementation](https://github.com/hbldh/bleak/blob/v3.1.0/bleak/backends/bluezdbus/scanner.py) · [BlueZ Device1 properties](https://bluez.readthedocs.io/en/latest/device-api/).

The scan opened a read-only filtered HCI socket and requested ordinary active LE discovery with duplicate reporting. It opened no GATT connection or pairing session and sent no application command. Active discovery allows the local controller to request scan responses. No bystander addresses, names, payloads or device-level traces were retained. The receipt SHA-256 is `8a275c48d18bd3b95152ecf185a75db3efd94cf937612c19cc41a2fb7a6930e4`.

## Verify

Run `python -m unittest -v fly_nose_io.competition.linux_ble.signed_phone.test_diagnose` from the repository root. Five offline tests cover the wrong-selector transcription, event lengths, later malformed reports, flags, fragmented data, both UUID list types, prefix lookalikes, unavailable RSSI and privacy of merged observations.

To repeat at a measured distance while the enrolled app is visibly advertising, supply its *current* session UUID and a new output path. The helper opens the read-only HCI event socket using the existing noninteractive sudo configuration on the Spark.

```bash
uv run --no-project --python 3.12 --with bleak==3.1.0 --with dbus-fast==5.2.0 \
  python -m fly_nose_io.competition.linux_ble.signed_phone.diagnose "$session_uuid" "$new_output"
```
