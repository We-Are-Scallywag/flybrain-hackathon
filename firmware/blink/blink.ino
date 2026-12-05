void setup() { pinMode(LED_BUILTIN, OUTPUT); Serial.begin(115200); }
void loop() { digitalWrite(LED_BUILTIN, !digitalRead(LED_BUILTIN)); Serial.println("tick"); delay(500); }
