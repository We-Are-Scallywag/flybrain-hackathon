# Signed iPhone 16 session at the Spark receiver

**No enrolled UUID was received.** From 14:02:33 to 14:03:01 Pacific on December 5, 2026, the physical `hci0` USB adapter delivered 2,435 valid LE Extended Advertising Report events in a 28.000 s sample. Brian supplied the session UUID of the signed foreground app on his Mac-connected iPhone 16. The distance from that phone to the Spark antenna was unconfirmed. The observation cannot distinguish physical separation, foreground advertising state, RF loss or absence of a particular advertised field. There is no phone RSSI, distance or search result in this sample. [Original two-line hardware receipt](physical-hci0.jsonl).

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

Run `python -m unittest -v fly_nose_io.competition.linux_ble.signed_phone.test_diagnose` from the repository root. Four offline tests cover event lengths, later malformed reports, flags, fragmented data, both UUID list types, prefix lookalikes, unavailable RSSI and privacy of merged observations.

To repeat at a measured distance while the enrolled app is visibly advertising, supply its *current* session UUID and a new output path. The helper opens the read-only HCI event socket using the existing noninteractive sudo configuration on the Spark.

```bash
uv run --no-project --python 3.12 --with bleak==3.1.0 --with dbus-fast==5.2.0 \
  python -m fly_nose_io.competition.linux_ble.signed_phone.diagnose "$session_uuid" "$new_output"
```
