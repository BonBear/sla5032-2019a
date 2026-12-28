# SLA5032 rev 2019A: reverse engineering notes

Source: `../sla5032_eeprom_backup_8k.bin` (24C64 EEPROM, 8 KB, mirrored at 0x2000; not in git).
Tools: `fx2_unpack.py` (C2 unpacking) and `dis8051.py` (disassembler with FX2 register names).

```
python fx2_unpack.py ../sla5032_eeprom_backup_8k.bin fx2_code.bin
python dis8051.py fx2_code.bin 0470 0481 0492 04A3 04B5 04C7 04D9 04EC 04F8 0003 > fx2_code.asm
```

## EEPROM image
- C2 boot: VID 2961, PID **66A0** (still enumerates as 66B0: the firmware changes descriptor/ID), I²C 400 kHz.
- Code: 0x0000–0x0F17 (3864 bytes), the last record writes CPUCS=0 (starts the CPU).
- Address 4000 (0x0FA0), where sigrok reads the key, is **empty (FF)**. There is no key anywhere in the EEPROM.

## USB commands (EP4 OUT → EP8 IN), jump table at 0x0455, index = cmd-1
| Cmd | Handler | Function |
|---|---|---|
| 1 | 0x0003 | INIT_FW_UPLOAD: pulses PROG_B (IOA bit 3) on the FPGA |
| 2 | 0x0641 | UPLOAD_FW_CHUNK: bit-bangs Xilinx *slave serial* on port A (bit 0 = DIN, bit 1 = CCLK) |
| 3 | 0x0C52 | READ_REG: I²C read from address **0x70** |
| 4 | 0x0CBB | WRITE_REG: I²C write to address **0x70** (through 0x0BA6) |
| 5 | 0x0B26 | READ_MEM: reads the EEPROM, I²C address **0x51** |
| 6 | 0x0B67 | **WRITE_MEM: writes the EEPROM, I²C 0x51; not used by sigrok** |
| 7 | 0x04D9 | writes the next byte to IFCONFIG (0xE601) |
| 8 | 0x04EC | IFCONFIG = 0x83 + FPGA reset (like cmd 1) |
| 9 | 0x04F8 | reads one byte (purpose unknown) |

## Conclusions
1. The FX2 firmware does **no** key calculation. It only passes registers 16/17 on over I²C to device 0x70.
2. **[Wrong, see 2026-12-27]** Device 0x70 answers even before the FPGA is configured (reg2 = 0x45). This suggests that **the ATmega8A is at 0x70** and handles the registers/key check, or that the FX2 returns an old buffer value. It needs to be verified.
3. **[Wrong, see 2026-12-27]** That reg2 changes from FFFFFFFF to 00000000 when 0x641381F6 is written shows that the key is compared somewhere, but the value is wrong for this unit. The key is probably **unique for each unit**.
4. On older boards the manufacturer wrote the key to EEPROM@4000 with command 6. On this board that was never done, or the 2019 software gets the key in another way.

## Corrections and new findings (2026-12-27)
- **Nothing answers at 0x70.** Cmds 3, 4 and 5 share the RAM buffer 0xE000. Without an ACK, cmd 3 sends back what was already there. That is why the key `0x641381F6` gave "reg2 = 0": it was the echo of k1 = 0. So the key has never been tried by the FPGA.
- I²C scan from our own RAM firmware: only **0x51** (EEPROM) answers, both before and after the upload. The ATmega8A is not on that bus.
- **0xA0 is handled by the silicon.** Reading while the CPU runs collides with its code fetches and gives garbage. Stop the CPU first (`0xE600 = 1`), and both reading and writing work. So our own FX2 code in RAM works without touching the EEPROM.
- **The FPGA is configured** by `sysclk-sla5032.bit` (`fpga_check/lab/control_test.py`), but the design cannot reach the FX2 on this board: the pins are different.
- Findings for the pin map: PA2 (SLOE) and PA5 (FIFOADR1) are connected, PA4 (FIFOADR0) and PA7 are always 0, PA1 (CCLK) and PA6 (PKTEND) have pull-ups. The FD bus, SLOE and DIN have no pull-up.
- **The bitstream's I/O table** is decoded with `bitstream/iob_decode.py`: 268 records of 8 bytes at the end of the FDRI block, in the order bank 2, 3, 0, 1. Check: 96 of 96 DDR2 pins agree with the pin list. Ordinary I/O (banks 0 and 2): 37 inputs, 28 outputs, 1 bidirectional (D9, probably SDA).
- **A modified bitstream can be loaded** if COR1 gets CRC_BYPASS (0x3D00 → 0x3D10) and all seven CRC values are set to `9876DEFC`. A zeroed I/O record gives a pull-down after start, which is used to find balls (`fpga_check/lab/map_nets.py`).
- Sources: AMD's pin lists (`6slx16ftg256pkg.txt`, `6slx16csg324pkg.txt`) and fpgatools (`libs/parts.c`, `parts.h`, `bit.h`).

## Attempt with our own RAM firmware (2026-12-09)
**The conclusions in this section are wrong, see the corrections above.**
- `i2cscan/` contains an I²C scanner that only reads, and a loader. It never starts.
- `i2cscan/diag_a0.py` shows why: reading with 0xA0 gives garbage (`53 91 53 91 ef 90 …`) instead of the code in RAM. On this unit **0xA0 is handled by the original firmware and not by the FX2 core**, probably because RENUM=1. So CPUCS writes and RAM loads never reach the silicon, and the firmware crashes on the data, which ends up in its buffers.
- Loading our own code over USB is therefore not possible without changing the EEPROM. That can be undone with the backup, but is permanent until it is written back.

## Possible next steps
- **Our own FX2 firmware in RAM** (vendor request 0xA0 is in the FX2 silicon and does not write to the EEPROM). With it you can scan the I²C bus and see whether the ATmega8A has an address of its own, talk freely to 0x70 and study how reg2 reacts.
- **Measure the signals** between the ATmega8A and the FPGA (with another logic analyzer or an ESP32) while the unit starts and receives the key.
- **A USB recording with the manufacturer's software** (see `../docs/vendor_software.md`) gives the key directly. It can then be written to EEPROM@4000 with command 6, and sigrok works without patching.
