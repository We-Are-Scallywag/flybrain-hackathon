# Battery-only Bittle bench, December 5, 2026

The Spark used its own Bluetooth adapter to query the USB-enrolled Bittle X. Both identity queries returned B10_260527. USB remained attached during the first wireless query. The stable Bittle USB node disappeared before the second query and was absent during the three motion trials. None of these trials opened a USB serial port. A single operator supervised the battery switch. Each motion trial rediscovered the enrolled dog, checked its model and firmware on the same GATT connection, and sent one gait request. The forward command came from the operator. The firmware, phone recognition circuit and room simulation played different roles in other experiments.

| Setup | Host writes and notifications | Independent observation |
|---|---|---|
| Supported with feet clear | One 250 ms native forward command. The board replied with two `wkF` notifications. Its first `up` arrived 245.2 ms after the second `wkF`. The strict 250 ms timing check rejected the receipt and requested a fallback stand. The final `k` could refer to that stand. | Operator reported “Feet cycled briefly, then stayed still.” |
| On floor facing a marked three-foot circle | One 1,000 ms forward command. Host requested stand 1,002.0 ms after the forward write started. Received `wkF` twice, then `up`, `k`, `k`. | Independent circle-entry outcome was not supplied for this first floor command. |
| Reset on floor facing the circle | One 3,000 ms forward command. Host requested stand 3,003.3 ms after the forward write started. Received `wkF` twice, then `up`, `k`, `k`. | Operator reported “Center entered the circle and dog stopped upright.” |

All times are host monotonic times. The floor trials used an independent host stop deadline while the command link remained connected. Neither the telemetry nor a report of stopping establishes the physical time to stand, the effect of disconnecting mid-gait, or a measured trajectory. The circle was an operator-placed floor marker. These runs had no BLE-phone trigger, robot-side circle detector, or autonomous arrival decision. The original journals end before the subsequent operator reports and are preserved verbatim.

[USB-attached wireless identity](robot-ble-identity-usb-attached.json) · [Battery-only identity](robot-ble-identity-battery.json) · [Supported pulse](battery-supported-pulse.jsonl) · [One-second floor command](battery-floor-circle.jsonl) · [Three-second floor command](battery-floor-circle-3s.jsonl) · [Operator observations](observations.json)
