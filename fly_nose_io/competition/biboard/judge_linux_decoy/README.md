# Use a Linux laptop as the second beacon

Use one XIAO running the [target beacon](../judge_beacon) and a Linux laptop with BlueZ, a powered Bluetooth LE adapter that supports advertising, and permission to register advertisements. The XIAO transmits the target ending in `0bc3`. The laptop transmits the enrolled decoy ending in `c351`. Keep each UUID on a single transmitter. Set the laptop farther from the dog than the target. USB can connect this same laptop to the dog.

1. Start `bluetoothctl` in a fresh terminal. Enter `show`. Check `Powered: yes` and at least one supported advertising instance. If the intended adapter is off, use `power on`. If the laptop has multiple adapters, use `list` and then `select <controller-address>` first.
2. Enter these commands at the interactive prompt. The UUID goes in the primary advertisement’s service list so the dog can receive it with a passive scan.

   ```text
   menu advertise
   name off
   tx-power off
   uuids 99967528-0625-472c-8271-6963cb45c351
   interval 100 100
   back
   advertise broadcast
   ```

3. Wait for `Advertising object registered`. Leave that terminal running. In a second terminal follow the [robot control guide](../CONTROL.md) and start with `dog sniff`. Verify at least two reports per role in repeated windows (`counts=target,decoy`), then `selected=target` after teaching. The requested interval is 100 ms. The robot log measures actual reception. If registration fails, read the BlueZ error and check the adapter’s advertising support and available instances before attempting motion.
4. After the trial, in the original Bluetooth terminal enter `advertise off`, wait for the unregister/release message, then `quit`. If you turned on a previously powered-off adapter solely for the demo, return it to its original power state after unregistering.

**Verification.** On the Spark, BlueZ 5.88 accepted this primary service UUID and reported the configured interval as 100–100 ms with advertising disabled. Advertisement registration, over-the-air delivery, and dog reception from this Linux decoy await a physical test. The recorded two-phone trials used an iPhone as the decoy. See the [BlueZ command reference](https://man.archlinux.org/man/bluetoothctl.1.en) and [advertising options](https://man.archlinux.org/man/bluetoothctl-advertise.1.en).
