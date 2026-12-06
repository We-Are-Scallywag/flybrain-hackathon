# Choose the enrolled target and decoy over BLE

A board running the optional wireless enrollment profile accepts two arbitrary, distinct, nonzero 128-bit service UUIDs before its first sensing session. The installed defaults work immediately after boot. A successful enrollment replaces both selectors and both corresponding sets of olfactory input channels in RAM. The first successful scanner arm freezes the pair for that boot, for USB and BLE callers alike. On reset the compiled pair returns. Identifying a service UUID does not authenticate the transmitter.

With the intended dog supported and idle, use its verified control address and the private 32-byte key for this installation. Use the actual lowercase hyphenated service UUID from each enrolled advertiser. This command configures the pair only. A later sensing session can check role counts while each source is independently paused.

```sh
uv run --no-project --with bleak python -m fly_nose_io.competition.biboard.ble_enrollment.client \
  --address "$DOG_ADDRESS" --key "$CONTROL_KEY_FILE" --target "$TARGET" --decoy "$DECOY"
```

The client discovers only the dedicated control service and uses three acknowledged 17-byte writes to characteristic `7656c405-31e1-4a8e-baad-f15b17e00001`. These fit the default ATT MTU of 23. On that connection it first reads the 16-byte nonce from the existing challenge characteristic (suffix `c402` in the first UUID group).

1. Byte 1 (value 0x01) then the target’s 16 UUID bytes in standard most-significant-byte-first order.
2. Byte 1 (value 0x02) then the decoy’s 16 UUID bytes in the same order. These two frames only populate a provisional buffer.
3. Byte 1 (value 0x03) then the first 16 bytes of HMAC-SHA256 with the installation key over the exact concatenation of ASCII `FlyNoseEnroll1`, the nonce, the target bytes and the decoy bytes. An accepted commit rotates the shared nonce. The client checks that transition. A disconnect drops the provisional buffer; a valid prior commit cannot be replayed after reconnection or nonce rotation. Writes do not arm the scanner or a gait.

For each UUID the receiver formats canonical lowercase hyphenated text, hashes ASCII `uuid:` plus that text with SHA-256, and reads successive big-endian 16-bit digest words modulo 53 until it has three distinct input channels. GAP advertising bytes are little-endian; the scanner’s existing selector parser performs this separate conversion. Distinct selectors can map to overlapping or colliding channel sets. Which sessions are heard and how well the model distinguishes them still require an on-air check.

## Stage and check offline

Stage the optional wireless control (or restrained-motion) profile with its dedicated control key as documented by that profile, then run the enrollment overlay once on the staged directory before compiling. This keeps both motor handling and the archived judge image separate from enrollment. Keep all keyed firmware binaries private.

```sh
python fly_nose_io/competition/biboard/ble_enrollment/overlay.py "$STAGED_FIRMWARE"
python fly_nose_io/competition/biboard/ble_enrollment/verify.py
```

The host verification uses C++11, libcrypto and Python's existing model exporter. It passed for 513 ordered pairs (1,026 canonical UUIDs), including the installed demonstration pair. It checks each signed commit, BLE advertisement byte order, both scanner roles and every selected channel, plus malformed IDs, zero IDs, duplicates, altered tags, reordered roles, disconnect, nonce replay and a frozen registry. The separately compiled ESP32 BiBoard wireless-control-plus-enrollment image used 1,599,881 bytes of program storage and 54,968 bytes of static RAM in the build report. These are compiler and host results. The actual dog’s volatile configuration, recognition and power-cycle behavior need bench confirmation.
