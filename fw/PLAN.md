# Our own firmware for the SLA5032: plan and work log

The goal is **our own FPGA bitstream** without a lock, loaded from the computer at every start.
The FX2 firmware in the EEPROM can stay as it is: it can already upload a bitstream
(cmds 1/2), read and write registers (cmds 3/4) and receive data on EP6.

If the bitstream answers on the same registers as the original, where reg2 always gives
`A5A5A5A1`, PulseView and sigrok-cli work **without changes and without a key**.

**Ground rule:** nothing permanent. The bitstream is gone when the USB cable is unplugged.
The EEPROM is not touched. The backup is in `../sla5032_eeprom_backup_8k.bin` (not in git).


## State (saved 2026-12-27)

- **Our own bitstream runs in the FPGA** (`fw/pinfinder/`, 2026-12-27). With it, all nets between the FX2 and the FPGA in banks 0 and 2 are confirmed,
  except FLAGA, which is not there. The whole table, with how each pin was verified: `fw/pinmap.csv`.

  | FX2 | Ball | FX2 | Ball | FX2 | Ball | FX2 | Ball |
  |---|---|---|---|---|---|---|---|
  | FD0 | R9 | FD4 | L7 | FD8 | M6 | FD12 | T5 |
  | FD1 | T9 | FD5 | N9 | FD9 | M7 | FD13 | R5 |
  | FD2 | P9 | FD6 | N8 | FD10 | T6 | FD14 | P5 |
  | FD3 | T8 | FD7 | T7 | FD11 | P6 | FD15 | T4 |
  | SLOE + FIFOADR1 | M9 | SLRD (RDY0) | P4 | SLWR (RDY1) | N5 | DIN | P10 |
  | FLAGB | L10 | FLAGC | R7 | IFCLK | N6 | PKTEND | T3 |
  | SCL | M10 | SDA | P11 | Clock U10, 100 MHz | P8 | CCLK | R11 |

  (`map_nets.py` earlier gave L10/M10 for FD0/FD1. That was wrong and is corrected.)
- FIFOADR0 (PA4) and PA7 are always 0. PKTEND (PA6) and CCLK (PA1) have pull-ups.
- DDR2: both chips follow the Spartan-6 standard pins (MCB banks 1 and 3) in the original design. Proven on the 2019A board 2026-12-28 (`fw/ddr/mem_test.py`).
- **All 32 channels are mapped** (2026-12-28, `fw/pinmap.csv`), all in bank 0. Measured with `pinfinder.py --channels --otii` (Otii Arc, 3.3 V, 20 mA limit).
  Each input goes through resistors, capacitors and protection circuits straight to the FPGA. CH0 draws 33 µA at 3.3 V, that is about 100 kΩ.
- **Left in phase 2:** the LEDs, the threshold voltage and the ATmega8A. Not needed for a first capture. **Next step: phase 4**, streaming the channels to the computer.
- A11 and A12 are held low more strongly than the FPGA's pull-up. T10 is weakly high. M11 and N12 are at an intermediate level (high only with the low threshold).
- The FPGA's internal clock (CFGMCLK) measures 54.7 MHz on this unit.
- Unexplained: in the whole measuring sequence FD10–FD15 also move when FD1 is pulsed, but not when FD1 is tried alone (7 of 7 attempts). Does not affect the map.
- **ISE 14.7 is installed** (WebPACK) and the licence `Xilinx.lic` in the project folder works. Do not share the licence file.
- **pinfinder:** only RDY0 (P4) and RDY1 (N5) are outputs, and the script refuses to load if ISE's `.pad` report shows anything else.
  Build: `fw/ise/ise.sh run bash pinfinder/build.sh up|down|float|low` (about 35 s). Run: `python fw/pinfinder/pinfinder.py`. Simulation: `build.sh sim`.
- The ISE agreement (4b) forbids reverse engineering files that ISE has created. Use ISE's own reports (`.pad`) for our bitstreams, not `iob_decode.py`.
- **ISE in Docker:** `fw/ise/ise.sh check` checks the installer file, `fw/ise/ise.sh install` installs ISE and `fw/ise/ise.sh run <command>` runs in the container with `fw/` as `/work`.
  Image `sla5032-ise:base` (Ubuntu 14.04), volume `ise147` = `/opt/Xilinx`. The container has a fixed MAC address (the licence's host ID, in `fw/ise/mac.local`) and no internet access.

### Earlier state (2026-12-10)

- **Phases 0–1 done.** FPGA confirmed: XC6SLX16-2C FTG256. Stitched pictures in `pictures/stitched/`:
  - top: `top_0.25.jpg` and the cut-out `top_1_crop_2500_2250_5500_4750.jpg`;
  - bottom: `bottom_karta_0.25.jpg` (the chosen version; "karta" = map).
- The bottom is accepted as it is: small double contours under the FPGA and at R84. If an area is needed more clearly,
  new microscope pictures are taken just there, instead of tuning the stitching further.
- The next step at that time: phase 2, the pin map. Begin with the analysis of the original bitstream (which balls are used and in which direction), which gives a
  check list. Then follow the traces FX2 → FPGA in the pictures and verify with a continuity tester, with the board unpowered.

---

## Phase 0: Preparations

| # | Task | Status |
|---|---|---|
| 0.1 | Backup of the EEPROM | ✅ |
| 0.2 | Microscope pictures of the **top** | ✅ 235 pictures in `pictures/pcb_top/` (PICA0252–0259 = the FPGA without its heat sink) |
| 0.3 | Microscope pictures of the **bottom** | ✅ 319 pictures in `pictures/pcb_bottom/`, see the photo guide below |
| 0.4 | Overview photo of the bottom (ordinary camera, straight from above) | ✅ |
| 0.5 | **Xilinx ISE 14.7 (Linux) in Docker**, instead of the Windows version. Environment: `fw/ise/` (`Dockerfile`, `ise.sh`, `webpack-install.txt`). Installed, licence in place | ✅ |
| 0.6 | Multimeter with a buzzer (continuity test) | Not needed: the pin map was measured electrically |

The Spartan-6 is not supported by open tools (Yosys/nextpnr/prjxray are for newer chips),
so ISE 14.7 is the only practical choice.

## Phase 1: Stitched board pictures

**FPGA confirmed from its marking:** `XC6SLX16-2C` in FTG256 (speed grade −2, commercial temperature),
date code 1837. Choose exactly that one in ISE.

**Status of the top:** ✅ done with `fw/stitch.py`, 224 of 235 pictures. The missing ones are connector pictures
out of focus and corner pictures against the table, and none of that is needed. The median seam error is 0.9 px in 1/4 resolution.
- `pictures/stitched/top_0.25.jpg`: overview, 10 667 × 5 914 px
- `pictures/stitched/top_transforms.json`: the placement of the pictures (for cut-outs in full resolution)
- `pictures/stitched/top_report.txt`: which pictures are included, and their rotation
- Cut-out in full resolution: `python fw/stitch.py pictures/pcb_top pictures/stitched --name top --render 1.0 --crop x0,y0,x1,y1 --on-top PICA0252,...,PICA0259`
  where the coordinates are pixels in `top_0.25.jpg`. Example: `top_1_crop_2500_2250_5500_4750.jpg` shows the FX2, the FPGA and the DDR2.
- Light: each picture is corrected for the microscope's light falloff and for local reflection haze before the pictures are blended.
  In the overlaps the picture with the least reflection counts the most. `--no-equalize` turns the correction off.
  `--reuse` renders again without matching the pictures again (about 30 s).

**Status of the bottom:** 319 pictures (PICA0260–0578) taken in a snake pattern, row by row. The last two rows
(PICA0534–0578) are taken with the microscope turned 180°. Large areas are empty solder mask, so ordinary point matching is not
enough. There are two versions to compare:
- `bottom_karta_*` (the chosen version): `fw/stitch_ref.py` with the phone photo `pictures/PCB_BOTTOM.jpg` as a map and neighbours
  in photo order. The neighbour positions of the row version are used as weak links (`--prior ... --prior-weight 0.01`), so that the edges
  end up right. Left: some double contours in the via field under the FPGA and at R84. Older attempts are in `bottom_karta_v1_*`
  (without support from the row version) and `bottom_karta_v2_*` (weight 0.05, blurrier middle).
- `bottom_rader_*` ("rader" = rows): `fw/stitch_rows.py` builds the rows first and then fits the rows together, with the snake pattern as a
  weak rule. The whole board with all four holes is included, but there are double contours at the bottom and the pin header is shifted in two parts.
- Commands:
  `python fw/stitch_ref.py pictures/pcb_bottom pictures/PCB_BOTTOM.jpg pictures/stitched --name bottom_karta --scale-ref 0.5998 --rot PICA0534-PICA0578:180 --prior pictures/stitched/bottom_rader_transforms.json --prior-weight 0.01`
  `python fw/stitch_rows.py pictures/pcb_bottom pictures/PCB_BOTTOM.jpg pictures/stitched --name bottom_rader --scale-ref 0.5998 --rot PICA0534-PICA0578:180`
  followed by `python fw/stitch.py pictures/pcb_bottom pictures/stitched --name <name> --reuse --render 0.25`.
  `--scale-ref 0.5998` = the phone photo's pixels per mosaic pixel, measured by matching.


1. Stitch the top into one large picture (`fw/stitch.py`).
2. Stitch the bottom in the same way.
3. Mirror the bottom and lay it over the top, aligned with the help of the holes
   and vias. That shows which vias go right through.
4. Label the components: U1/U2 DDR2, U3 FPGA, U9 FX2, IC1/IC3 EEPROM and unknown,
   U10 oscillator, the buffers at the inputs, J1, the LEDs and the ATmega8A
   (probably on the bottom).

**Important:** the BGA balls under the FPGA are not visible in any picture. But **under the FPGA on
the bottom** there is a field of vias, one for each ball that is routed out. It is the key to
the pin map.

## Phase 2: Pin map of the FPGA (the big job)

Result: `fw/pinmap.csv` with FPGA ball, signal, direction and how it was verified.

| Group | Number | Method |
|---|---|---|
| FX2 ↔ FPGA (FD0–15, SLWR, SLRD, FIFOADR, FLAGx, IFCLK, PKTEND, I²C SDA/SCL, port A: DIN/CCLK/PROG_B/DONE) | ~30 | The FX2's pins are known. Follow the traces in the pictures and verify with a continuity tester. |
| 32 inputs → buffers → FPGA | 32 | Follow in the pictures and verify with a continuity tester from the buffer's output to the via. |
| DDR2 U1/U2 | ~2×45 | The Spartan-6 has fixed pins for the memory controllers (MCB, banks 1 and 3). Check against ISE's MIG. |
| Clock (U10) | 1–2 | Must be on a GCLK pin. Follow in the picture. |
| LEDs, J1, threshold voltage (DAC/PWM?) | a few | Follow in the pictures. |

Additions that do not require writing anything:
- **Analysis of the original bitstream** (`sysclk-sla5032.bit`). It is not encrypted, and
  the IOB settings show which balls are used and in which direction. That gives a
  check list.
- **JTAG boundary scan** (SAMPLE mode, only reads), if J1 or test points turn out
  to be JTAG. Needs an FT2232H module.

Continuity tests are done **only with the board unpowered** (USB unplugged).

## Phase 3: The first bitstream of our own ("hello world")

- A minimal design: blink an LED and answer on reg2 = `A5A5A5A1` through an I²C slave at 0x70
  (or through the interface that phase 2 shows that the FX2 uses).
- **All pins that are not mapped for certain are left as inputs (floating)**. That is the
  only way a faulty bitstream can damage anything: two outputs driving against each other.
- Loaded with the logic of `scripts/sla5032_keytest.py` (cmds 1/2). Pull the cable and it is gone.

## Phase 4: Capture with internal memory (works 2026-12-28, `fw/sla/`)

- `sla_top.v` speaks sigrok's register protocol (I2C 0x70) with the **original code untouched in the FX2**. 32 channels, at most 200 MS/s, trigger,
  pre-trigger part and run-length coding to 8192 entries in block RAM. Rates above 200 MS/s give an empty capture on purpose.
- Build and simulate: `fw/ise/ise.sh run bash sla/build.sh bit|sim`, deliberate faults: `sla/mutants.sh`. After the build `sla_test.py` also makes
  `sla/build/firmware/sysclk-sla5032.bit` in sigrok's file format.
- Capture: `python fw/sla/sla_capture.py out.sr --rate 20M --samples 1M --trigger 0=r --view` (opens in PulseView).
- Proven on the board with a built-in counter: 163 captures in a row (1 GB) without errors, 39.5 MB/s, the right trigger point. EEPROM identical to the backup.
- **Tried with a real level on CH0 (2026-12-28, Otii Arc, 3.3 V, 20 mA limit):** steadily high, trigger on rising and falling edge right,
  clean rising edge. Threshold with LVCMOS33 about 1.5-1.6 V, with LVCMOS12 (`gen_ucf.py low`) 0.6-0.9 V, so there is no voltage divider.
  The Otii's noise shows as spikes of 5-10 ns (a pattern every 815 µs, also with the output off) and gives short disturbances when the level is below about 3 V.
- Direct control from PulseView works since 2026-12-28, see step 4 in phase 5. The earlier obstacle:
  sigrok's old libusb (1.0.20-rc3) turns on WinUSB's RAW_IO, and then Windows refuses reads that are not whole packets (512 bytes).
- Lesson: `slwr_n` must have the initial value 1. Otherwise garbage is written into the FX2's EP6 while the FPGA starts.

## Phase 5: Full speed with DDR2

- **Step 1 done (2026-12-28): 400 and 500 MS/s**, 32 channels, still 8192 entries in block RAM. ISERDES2 1:4 and coding of four samples per clock.
  Two bitstreams, `build.sh bit 500|400` → `build/sla_500.bit`, `sla_400.bit`; `sla_capture.py` chooses by itself. The 500 variant gives all of sigrok's rates
  except 400 and 200 MS/s. The divider 3 is not supported. Version 1 (at most 200 MS/s) is in `fw/sla/v1/`.
  Proven: counter, dividers 1-99999 and trigger on all four sample positions without errors in both, 216 captures in a row, whole edges from the Otii on CH0.
- **Step 2 done (2026-12-28): both DDR2 chips work** (`fw/ddr/`). MIG 3.92 (`mig/gen.sh`), one shared PLL, uncalibrated termination (the RZQ pins M4
  and L12 are left alone). `python fw/ddr/mem_test.py --mhz 250|312 --soak 60`: all of 2 x 128 MB without errors, 52 GB at 250 MHz and 64 GB at 312.5 MHz,
  about 1.2 GB/s per chip. The chips' speed grade (marking D9LHT) could not be found, so 312.5 MHz is tried, not confirmed by a data sheet. Simulation with Micron's models never finished (the free ISim is too slow).
- **Step 3 done (2026-12-28): the capture uses DDR2** (`fw/sla/sla_top.v` version 4, `mem_port.v`). Always room for 66.06 million samples even if every
  sample is different, 500 MS/s on 32 channels; quiet signals fit for much longer (at most 64 million + 64 million samples per capture). The memory is a ring, so the pre-trigger part can
  be long (at most 3/4 of the memory). The memory format is described at the top of `sla_top.v`. R25 = memory status (3 = all well).
  `sla_test.py` tests both variants. Version 3 (block RAM only) is in `fw/sla/v3/`.
- **Step 4 done (2026-12-28): direct control from PulseView and sigrok-cli** (`fw/pulseview/`).
  - `libusbK_shim.c` becomes a small `libusbK.dll` that lies beside the program in a copy of sigrok (`pulseview/`, outside git). It passes everything
    to Windows' own `winusb.dll` except the setting RAW_IO, and empties the USB buffer before each read-out (see below). The installed PulseView, the USB driver and Windows are not changed.
  - Install: `fw/pulseview/install.ps1`. Start: `fw/pulseview/PulseView-SLA5032.cmd` (points out our bitstream, so that the original from 2014 is never loaded).
  - `sla_top.v` version 5: **one** bitstream, `build/sla.bit`, that switches its clock between 500 and 400 MHz by itself. All 15 rates that sigrok-cli was tried with (500 MS/s to 100 kS/s) work.
    `sla_500.bit` and `sla_400.bit` are no longer needed. The switching buffer must be at BUFGMUX_X2Y11, the only one with a direct path from the clock pin P8.
  - Ready-made package for others, without Visual Studio: `fw/pulseview/release/make_release.py`.
  - Evidence: `fw/pulseview/sigrok_test.py` (every sample checked against the counter) and `fw/sla/sla_test.py`.
  - sigrok's driver rounds the number of samples down to whole 256.
  - **Interrupted read-out:** if a program is stopped in the middle of a read-out, data stays in the FX2, and the next capture was shifted or garbage without any error message.
    The cure is in the DLL and in `sla_test.py` (`empty`): let the FPGA fill the FX2 to a packet border, rewind, read one packet at a time, and send one extra packet so
    that the DATA0/1 count agrees. Tested in `sigrok_test.py` with whole and half packets left.
  - Deliberate faults: `fw/sla/mutants.sh` (17 of them, about 20 minutes; names as arguments run only those).
- **Fast signals on all channels tested (2026-12-28)** with an ESP32-C3, see `fw/esp32c3_signals/`.

## Phase 6: Maintenance

- `fw/pulseview/PulseView-SLA5032.cmd` points sigrok to our bitstream, so nothing needs to be replaced in `%LOCALAPPDATA%\sigrok-firmware\`.
- Document everything in `fw/` and possibly share it with the sigrok community, since others have
  the same 2019A problem.

---

## Photo guide for the bottom (and for retaking the top)

The pictures of the top are good (4608×3456, sharp traces), but a few things make
the stitching harder:
- The pictures have **different rotations**. Some are upside down compared with others, for example
  the FX2 picture PICA0102 compared with other parts.
- **Exposure and white balance vary** between the pictures.
- The order is not a regular grid.

Do this for the bottom:
1. **Keep the board in the same direction all the time.** The USB connector to the left, just as in
   `images/pcb.jpg`. Move the board or the microscope, but never turn it.
2. **Lock magnification, focus, exposure and white balance** (manual mode, if the microscope has it).
3. **30–40 % overlap** between neighbouring pictures, both sideways and vertically.
4. **A grid, row by row:** begin at the top left, go right, one step down,
   go left (snake pattern). Write down the number of rows and columns.
5. **Take extra pictures of the field under the FPGA** with slightly higher magnification if
   needed. Every via should be distinguishable there.
6. Diffuse light (ring light), and avoid glare from the gold pins. Slightly slanted light
   helps the traces show on black solder mask.
7. Put the pictures in `pictures/pcb_bottom/` and write the number of rows and columns in a file
   `pictures/pcb_bottom/grid.txt`, for example `rows=12 columns=18 snake=yes`.

Preferably also take **a couple of ordinary overview photos** of both sides straight from above. They
are used as a map when the microscope pictures are placed.
