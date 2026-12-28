# Sysclk SLA5032 (2019A) in PulseView with our own FPGA code

The Sysclk SLA5032 is a logic analyzer with 32 channels and 500 MS/s. Units marked **`SLA5032_2019A`** do not work in sigrok/PulseView: the bitstream that sigrok uses (from 2014) is made for a different board layout. This project has its own bitstream for the 2019A board, and a small DLL that makes sigrok's driver work in Windows 11.

![SLA5032](images/box.jpg)

## What works
- 32 channels, up to 500 MS/s, and at least 66 million samples however much the signals change (2 × 1 Gbit DDR2).
- Trigger on level and edge, also with data from before the trigger.
- Direct control from PulseView and sigrok-cli, or with the Python scripts in [fw/sla/](fw/sla/).
- Tested with fast signals on all 32 channels: UART up to 5 Mbaud, clocks up to 40 MHz and SPI up to 40 MHz. SPI at 80 MHz is marginal with loose wires.

The bitstream is only loaded into the FPGA's working memory and is gone when USB is unplugged. The original USB firmware is used as it is, and nothing is written to the EEPROM.

## Getting started (Windows)
1. Check that the board is marked `SLA5032_2019A` and that the USB ID is `2961:66B0`. **Do not use the bitstream on other revisions**, since their pins are different.
2. Install [sigrok-cli and PulseView](https://sigrok.org/wiki/Downloads) (64-bit nightly builds) in `C:\Program Files\sigrok\`.
3. Change the device's USB driver to **WinUSB** with Zadig (comes with PulseView).
4. Download the zip file from the [latest release](https://github.com/BonBear/sla5032-2019a/releases/latest), unpack it and run `Install.cmd`. It makes its own copy of sigrok beside itself. The installed version is not changed.
5. Start with `PulseView-SLA5032.cmd`. The ordinary PulseView shortcut cannot open the device.

**From the source code instead:** install Visual Studio Build Tools (C++), which builds the DLL, and run this once. The copy of sigrok ends up in `pulseview\`. Start with `fw\pulseview\PulseView-SLA5032.cmd`.

```powershell
powershell -ExecutionPolicy Bypass -File fw\pulseview\install.ps1
```

Without PulseView: `pip install numpy pyusb libusb-package`, then `python fw/sla/sla_capture.py out.sr --rate 500M --samples 1M`.

## Warnings
- **Do not load the old `sysclk-sla5032.bit` from 2014** on a 2019A board. It drives 28 outputs that are connected to something else. The launcher above makes sure that our file is used.
- **Do not connect more than 3.3 V directly to an input, and no negative voltages.** For 5 V signals, see [Input circuit and voltage limits](#input-circuit-and-voltage-limits). The ±50 V in the sigrok wiki does not hold as a continuous voltage on the 2019A board.
- The threshold was first measured to about 1.5 V, but on 2026-12-28 CH0 read high already at 0.9 V. The exact level is not settled.
- Loose wires give crosstalk with fast signals: use short wires and several grounds.
- The channels are within about ±2 ns of each other, but CH0 is up to 3 ns ahead of the others.

## Contents
| Folder | Contents |
|---|---|
| [fw/sla/](fw/sla/) | The bitstream (Verilog and finished file), simulation, tests and `sla_capture.py` |
| [fw/pulseview/](fw/pulseview/) | DLL, installer and launcher for PulseView, and a test against sigrok-cli |
| [fw/pinmap.csv](fw/pinmap.csv) | Verified map of the FPGA pins |
| [fw/pinfinder/](fw/pinfinder/) | The bitstream and script that produced the map |
| [fw/ddr/](fw/ddr/) | Memory controller and memory test |
| [fw/ise/](fw/ise/) | Xilinx ISE 14.7 in Docker. You get the installer and a licence from AMD yourself |
| [fw/esp32c3_signals/](fw/esp32c3_signals/) | Test signals from an ESP32-C3 and scripts that check the measurement |
| [fw/PLAN.md](fw/PLAN.md) | Work log: how everything was made and what is proven |
| [re/](re/) | Analysis of the original USB firmware and bitstream, see [RE_NOTES.md](re/RE_NOTES.md) |
| [scripts/](scripts/) | Scripts from the troubleshooting |
| [docs/](docs/) | Older notes, among them the [troubleshooting](docs/troubleshooting.md) |
| [images/](images/) | Photos: [top](images/pcb_top.jpg), [bottom](images/pcb_bottom.jpg), [with heat sink](images/pcb.jpg) |

`fw/stitch*.py` stitch microscope pictures of the board. The pictures (`pictures/`, 1.6 GB) and the EEPROM backup are not in git.

## Building the bitstream yourself
Only needed if you want to change it. Requires Docker, Git Bash and Xilinx ISE 14.7, which AMD offers free of charge as WebPACK. ISE and the licence file are not included here, so you get them from AMD:

1. **Create an account** at AMD: [registration](https://www.amd.com/en/registration/create-account.html).
2. **Download ISE 14.7:** [AMD's page for ISE 14.7](https://www.amd.com/en/support/downloads/adaptive-socs-and-fpgas/legacy-ise/v2012_4---14_7.html), under *Full Installer for Linux*. The file is `Xilinx_ISE_DS_Lin_14.7_1015_1.tar` (6.1 GB). Put it in the top folder of the repository. The version for Windows 10 and 11 is not the right one.
3. **Choose a host ID.** The licence is tied to a network address (MAC), and the container gets the one you write in `fw/ise/mac.local`, for example `02:42:ac:11:00:02`.
4. **Create the licence:** sign in to [AMD's licensing page](https://account.amd.com/en/forms/license/license-form.html) and generate a node-locked *ISE WebPACK* licence for 64-bit Linux, with the address from step 3 as an Ethernet MAC host ID. See also [AMD's licensing FAQ](https://www.amd.com/en/products/software/adaptive-socs-and-fpgas/licensing-faq.html). Save the file as `Xilinx.lic` in the top folder. Git ignores it. Do not share it.
5. **Install ISE** with `fw/ise/ise.sh install`. It checks the installer file, builds a container image and installs ISE WebPACK in the Docker volume `ise147`. On the way you read and accept the licence agreements. It takes 5-20 minutes and needs about 40 GB of free disk space while it runs.

Generate the memory controller once. Its pins and timing constraints come from Xilinx's tools and are not in the repository:

```bash
fw/ise/ise.sh run bash ddr/mig/gen.sh        # runs Xilinx's memory generator (MIG)
python fw/ddr/mig/make_pair.py               # adapts the result to this design
```

Then build and simulate:

```bash
fw/ise/ise.sh run bash sla/build.sh bit
fw/ise/ise.sh run bash sla/build.sh sim
```

## The hardware
Cypress FX2 (USB), Xilinx Spartan-6 XC6SLX16-2 FTG256, two DDR2 chips, 24C64 EEPROM and ATmega8A.

### Input circuit and voltage limits
Measured on one unit on 2026-12-28. The resistors were measured on one channel with a multimeter, the current on CH0. The other channels look the same. How the parts are connected is read from a photo and the measurements, not traced.

```
CHx -- 40 ohm --+-- 40 ohm --+--+--+-- FPGA
                +---- C -----+  |  |
                          100 k  V05 (protection)
                                |  |
                               GND GND
```

- CH0 draws current as a plain 100 kΩ up to 4.0 V on the pin, the highest level tried. Nothing in the protection starts to conduct below that.
- There is only 80 Ω in series and practically no attenuation. At 50 V the current would be about 0.5 A and burn the resistors.
- The protection is marked `V05`, probably an SRV05-4 made for 5 V lines. It is not expected to hold 5 V down to a level that suits the FPGA.

| Signal | Connection |
|---|---|
| Up to 3.3 V | Direct |
| 5 V | 10 kΩ in series and 20 kΩ from the channel to GND, one pair per channel. Gives about 3.1 V on the pin |
| Above 5 V, or negative | Not with this divider |

The divider is tested with steady levels up to 4.5 V in (2.8 V on the pin). The value for 5 V is calculated. Fast signals through it are not tested, so use a level shifter for those.

## Sources
- [sigrok: Sysclk SLA5032](https://sigrok.org/wiki/Sysclk_SLA5032) and the driver `sysclk-sla5032` in [libsigrok](https://github.com/sigrokproject/libsigrok)
- [EEVblog: SLA5032 logic Analyzer & Pulseview](https://www.eevblog.com/forum/testgear/sla5032-logic-analyzer-pulseview/), others with the same problem on 2019A boards
- [fpgatools](https://github.com/Wolfgang-Spraul/fpgatools), facts about the Spartan-6

## Licence
[MIT](LICENSE). The licence covers the project's own material. Files that Xilinx's tools generate for the memory controller are not included. sigrok, PulseView and ISE are not included either and have their own licences.
