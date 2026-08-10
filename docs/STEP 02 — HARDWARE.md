# STEP 02 — HARDWARE.md

## Hardware Specifications
To fit our €5,000 budget and minimize time-to-market, the MVP uses 100% Commercial Off-The-Shelf (COTS) components. This avoids custom PCB layout cycles and regulatory certification hurdles for initial testing. The Device itself stays audio-only; cameras and speakers are customer-owned network accessories that are paired with the Device.

| Component | Specification | Estimated Cost (EUR) | Purpose |
| :--- | :--- | :--- | :--- |
| **Microcontroller** | ESP32-S3-WROOM-1 dual-Type-C core board, **N16R8 preferred** (16MB Flash, 8MB octal PSRAM); N8R2 (8MB Flash, 2MB quad PSRAM) is the floor | €6.00 | Core computation, Wi-Fi connectivity, I2S interfacing, on-device classifier. |
| **Microphone** | INMP441 I2S MEMS omnidirectional module (24-bit, 61 dB SNR, ~120 dB SPL AOP) | €2.50 | Digital sound capture (avoids analog noise). |
| **Power Supply** | 5V ≥1A USB-A mains adapter + USB-C cable (USB-C for the S3-DevKitC-1) | €5.00 | Mains power source. |
| **Enclosure** | IP55 polycarbonate or ABS electrical junction box, no pre-cut openings | €4.10 | Protects electronics, provides pre-drilled look. |
| **Misc** | Connecting wires, 2:1 polyolefin heat-shrink tubing, liquid electrical tape, hot glue, mounting tape | €2.00 | Mechanical assembly, joint insulation and strain relief. |
| **Total BOM** | | **€19.60** | Cost per device at low volume. |

### Approved substitutions

| Slot | Approved alternate | Notes |
| :--- | :--- | :--- |
| Microphone | SPH0645LM4H | Drop-in: identical 6-pin pinout (VDD/GND/L-R/WS/SCK/SD) and 24-bit MSB-justified I2S framing, so `firmware/src/main.cpp` needs no change. Slightly better SNR (65 dB); INMP441 is the cheaper and more available part but is NRND at TDK, so re-check supply before volume builds. |
| Enclosure | ABS instead of polycarbonate | PC has better UV stability for outdoor mounting; ABS is acceptable for sheltered/indoor placements. |

> **The microcontroller slot is not substitutable.** ADR-0002 puts on-device sound classification (TFLite Micro) on the ESP32-**S3** specifically: it needs the flash/PSRAM budget and the S3's vector DSP instructions. A classic ESP32-WROOM-32 / NodeMCU-32S board (4MB flash, no PSRAM, Xtensa LX6) will run the dBA engine but cannot host the classifier — using one moves **Sound Class to V1.1**. `firmware/platformio.ini` also targets `board = esp32-s3-devkitc-1` with `ARDUINO_USB_MODE`/`ARDUINO_USB_CDC_ON_BOOT` native-USB flags that do not apply to a UART-bridge-only board.

### Microcontroller board notes (dual-Type-C S3 core board)

The sourced board is a generic ESP32-S3-WROOM-1 core board with **two USB-C ports**, sold in N8R2 and N16R8 variants. It is a DevKitC-1-compatible clone, so `board = esp32-s3-devkitc-1` and the GPIO numbering in the wiring diagram below apply unchanged.

| Consideration | Detail |
| :--- | :--- |
| **Variant choice** | **Buy N16R8.** ADR-0002 calls the classifier the biggest technical risk in V1; 16MB flash / 8MB PSRAM gives real headroom for a quantised model plus OTA slots, for a few cents more. N8R2 (8MB/2MB) meets the stated ADR minimum but leaves little room if the model grows. |
| **Which USB-C port** | One port is the S3's **native USB** (GPIO19/20), the other is a **USB-UART bridge**. The current `platformio.ini` flags (`ARDUINO_USB_MODE=1`, `ARDUINO_USB_CDC_ON_BOOT=1`) route `Serial` over native USB — so flash and monitor from the **native** port. Using the bridge port instead requires `ARDUINO_USB_CDC_ON_BOOT=0`, or the serial log will appear dead. |
| **PSRAM must be enabled** | PSRAM is **not** enabled in `platformio.ini` today, and the Arduino core leaves it off by default. Before classifier work: add `board_build.arduino.memory_type = qio_opi` for N16R8 (octal) or `qio_qspi` for N8R2 (quad), plus `-D BOARD_HAS_PSRAM`. Getting this wrong on an octal-PSRAM board causes boot loops, not a clean error. |
| **GPIO conflicts** | N16R8's octal PSRAM reserves **GPIO 35/36/37** — do not use them. The I2S pins below (14/15/16) are unaffected on both variants. Avoid strapping pins GPIO 0/3/45/46. |
| **Antenna** | If the variant shipped is the external-antenna version (U.FL connector rather than onboard PCB trace), the antenna **must** be attached — an unconnected U.FL board has a range of centimetres and will look like a flaky Wi-Fi bug during install. |

## Optional Paired Accessories

| Accessory | Specification | Est. Cost (EUR) | Purpose |
| :--- | :--- | :--- | :--- |
| **Paired Speaker** | Hikvision IP Speaker (e.g., DS-PA2A or later equivalent) with ONVIF/ISAPI support | €60–€120 | Direct deterrent: plays targeted, volume-controlled spoken warnings during Noise Events. |
| **Paired Camera** | Hikvision ONVIF camera with ISAPI and optional strobe/siren (e.g., AcuSense DS-2CD2xxxG2-IU/SL) | €60–€150 | Recording Trigger + Event Bookmark; optional Siren for high-risk outdoor zones. |

> Note: The Paired Speaker is the preferred V1 deterrent (see `docs/research/2026-08-05-neighbor-notification-camera-vs-speaker.md`). The camera Siren is an optional secondary deterrent for high-risk outdoor zones.

> Both accessories must be reachable over the venue LAN and drivable over **HTTP (ONVIF / Hikvision ISAPI)** — that is how `firmware/lib/speaker/speaker_manager.cpp` and `firmware/lib/camera/camera_manager.cpp` talk to them. Bluetooth, AUX-in, or app-only "cloud" speakers and cameras cannot be triggered by the Device and are not usable, at any price.

## Deployment Aids (not part of the per-device BOM)

| Aid | Specification | Est. Cost (EUR) | Purpose |
| :--- | :--- | :--- | :--- |
| **Wi-Fi Range Extender** | 2.4 GHz repeater, USB-powered | €5.20 | Optional pilot-site aid where the mounting point (delivery area, yard) is out of AP range. The Device is 2.4 GHz-only, so a single-band repeater is sufficient. |

> Repeater caveats for pilot installs: many cheap repeaters expose a **separate SSID** (provision the Device against that SSID, not the host one), halve effective throughput, and drop idle TCP sessions. The Device holds a persistent MQTT connection (`STEP 10`), so verify the keepalive survives the extra hop before leaving a site.

## Wiring Diagram (I2S Connection)

```text
INMP441 / SPH0645LM4H Mic      ESP32-S3 DevKit
------------------         ----------------
VDD ---------------------> 3.3V
GND ---------------------> GND
L/R ---------------------> GND (Left Channel)
WS  ---------------------> GPIO 15 (I2S Word Select)
SCK ---------------------> GPIO 14 (I2S Serial Clock)
SD  ---------------------> GPIO 16 (I2S Serial Data)
```

## Manufacturing & Assembly Workflow
1. Solder a 6-wire ribbon cable directly from the microphone module to the ESP32-S3 DevKit GPIO pins (eliminating connectors to prevent vibration disconnects). Sleeve each joint in 2:1 heat-shrink tubing.
2. Drill a 2mm acoustic port hole at the bottom of the project box.
3. Glue the microphone module directly over the hole using hot glue (ensuring no glue blocks the sound port).
4. Secure the ESP32-S3 board inside the box using double-sided mounting tape.
5. Thread the USB power cable through a rubber grommet on the side of the box and connect it to the ESP32 board. Liquid electrical tape may be used on the ribbon-to-board joints for strain relief — **keep it clear of the microphone port and MEMS membrane**, as the solvent will wick in and destroy the mic.
6. Seal the enclosure. Total assembly time: ~15 minutes per unit.

> **IP rating after modification:** drilling the acoustic port and grommet hole voids the enclosure's rated IP55. Downward-facing port placement plus the grommet is adequate for sheltered mounting (under an eave, inside a loading bay). Fully exposed outdoor placement needs a hydrophobic acoustic vent membrane over the port — treat that as an open item before any weather-exposed install.