> History from the troubleshooting. The present state is in the [README](../README.md).

# Troubleshooting report: SYSCLK SLA5032 (v1.2 / 2019A)

**Purpose:** a summary of the troubleshooting, verified hardware, test results and next steps for getting a **SYSCLK SLA5032-v1.2** to work on Windows 11.

---

## 0. Result 2026-12-27 (read this first, replaces sections 3 and 4)

**The unit is not broken. The bitstream `sysclk-sla5032.bit` (2014) loads and starts, but is made for a different board layout than the 2019A board's.** No unlock key helps against that.

**Do not load `sysclk-sla5032.bit` needlessly (PulseView and sigrok-cli also do it).** It drives 28 outputs that are connected to something else on the 2019A board, probably the input buffers among others. The FPGA is cleared when USB is unplugged or when the FX2 firmware restarts.

| Question | Answer | Evidence |
|---|---|---|
| What is `b3 77 a5 fc`? | Random contents of the FX2's RAM, not an answer from the FPGA | `scripts/echo_test.py`: 18 of 18 register reads are echoes of the buffer at 0xE000 |
| Why did `READ_MEM` give 4 bytes? | An old answer was left in `EP 0x88`, so every answer came one step late | The same script found the next left-over answer (8 bytes of `ff`). `READ_MEM` works |
| Can the FX2's RAM be reached with `0xA0`? | Yes, if the CPU is stopped first (`0xE600 = 1`) | `re/fpga_check/halt_test.py`: 3864 of 3864 bytes agree |
| Is the FPGA configured? | Yes, 3 times out of 3. A wrong IDCODE and a truncated file are rejected, PROG_B resets | `re/fpga_check/lab/control_test.py` |
| Why does it not answer? | No ACK at I²C 0x70, and SLOE is not driven after the start. DIN, FD9 and FD10 get pull-downs, which is the default for pins that the design does not use | `re/fpga_check/lab/pin_test.py` |
| Are the pins really wrong? | Yes. The data bus FD0–15, SLOE, SLRD and SLWR are on balls that the design has as inputs or does not use | `re/fpga_check/lab/fx2_fpga_nets.csv` (measured) against `re/bitstream/original_pins.csv` (read from the bitstream) |

**Ways forward:** (1) get the manufacturer's `top.bit` for 2019A, or (2) our own bitstream according to `fw/PLAN.md`. `probe_v12.py` in section 4 is no longer needed.

---

## 1. Verified hardware and environment

* **Unit:** `SYSCLK SLA5032-v1.2` (PCB revision `SLA5032_2019A`)
* **USB descriptor:**
  * `VID:PID`: `2961:66B0`
  * `bcdUSB`: `2.00` (`0x0200`), `bcdDevice`: `0.00` (`0x0000`)
  * `Manufacturer`: `SysCLK.taobao.com`
  * `Product`: `SYSCLK SLA5032-v1.2`
  * `Configuration 1, Interface 0, Alt 0` (`Class 0xff`, 4 bulk endpoints, `MaxPacket=512`):
    * `EP 0x02` (OUT, BULK)
    * `EP 0x04` (OUT, BULK): `EP_COMMAND` in `libsigrok`
    * `EP 0x86` (IN, BULK): `EP_DATA` in `libsigrok`
    * `EP 0x88` (IN, BULK): `EP_REPLY` in `libsigrok`
* **FPGA (`U3`):** verified visually under magnification as **Xilinx Spartan-6 `XC6SLX16 FTG256`** (`DIV1837`, speed grade `2C`).
* **Bitstream file:** `%LOCALAPPDATA%\sigrok-firmware\sysclk-sla5032.bit`
  * Size: `465 669` bytes
  * Design: `top.ncd;UserID=0xFFFFFFFF`
  * Target FPGA: **`6slx16ftg256`** *(matches the silicon on the board exactly!)*
  * Build date: `2014/12/24 15:42:53`
  * Xilinx sync word (`AA 99 55 66`) verified at exactly offset **`0x69`** (byte `105`), which matches `libsigrok`'s `#define BITSTREAM_HEADER_SIZE 0x69`.
* **OS and tools:**
  * Windows 11 64-bit
  * Working folder: `scripts`
  * USB driver (through Zadig): **`WinUSB`** (recommended and active)
  * Python stack: `pyusb` + `libusb-package` (gives a modern `libusb v1.0.30.12037`)

---

## 2. What we have tested and found

### A. Why `sigrok-cli` fails immediately (`Failed to open device`)
* `sigrok-cli` (`libsigrok 0.6.0-git-883c2ac`, built statically with an old **`libusb-1.0.20-rc3`** from 2015) opens the device and sends its first 3-byte command (`03 08 04` = `CMD_READ_REG` for `reg 2`) to `EP 0x04` without errors.
* Right after that it tries to read **4 bytes** from `EP 0x88`, which fails at once (~0.1 ms):
  * With `libusbK`: Windows I/O error `1784` (`ERROR_INVALID_USER_BUFFER`).
  * With `WinUSB`: Windows I/O error `1` (`Incorrect function`).
* **Conclusion:** `sigrok-cli` never even gets to try loading `sysclk-sla5032.bit`. The error comes from the old built-in `libusb-1.0.20` in `sigrok-cli` not working properly with Windows 11/WinUSB.

### B. Python + a modern `libusb v1.0.30` works at the USB level
* Through Python (`pyusb` + `libusb-package`) and `WinUSB`, `set_configuration()`, `claim_interface(0)` and `EP0 GET_STATUS` (`[2, 0]`) succeed.
* Sending `CMD_READ_REG` (`03 08 04`) on `EP 0x04` and reading from `EP 0x88` (with both a `512`-byte and a `4`-byte buffer) **succeeds without USB errors** and always returns 4 bytes:
  ```text
  b3 77 a5 fc  (reg2 = 0xB377A5FC, FPGA configured = False)
  ```
  *(The expected value when the FPGA is configured and unlocked according to `libsigrok` is `(reg2 & 0xFFFFFFF1) == 0xA5A5A5A1`.)*

### C. Full 1:1 `libsigrok` upload and unlock (`sla5032_diag.py`)
We implemented the exact sequence of `libsigrok` from `src/hardware/sysclk-sla5032/protocol.c`:
1. `CMD_INIT_FW_UPLOAD` (`0x01`) on `EP 0x04`.
2. `465 820` bytes (`256× 0xFF` + `sysclk-sla5032.bit[0x69:]`) split into `1 864` blocks of `250` bytes with `CMD_UPLOAD_FW_CHUNK` (`0x02 <len> <data...>`). All packets were sent without USB errors.
3. `la_cfg_fpga_done()`: reading an 8-byte unlock key from EEPROM address `4000` (`0x0FA0`) with `CMD_READ_MEM` (`05 0F A0 08`), which is then to be written to `reg 16` and `reg 17`, followed by `reg 14 = 0`.

**Decisive error in step 3 (`upload2.log`):**
```text
[READ  MEM 0x0FA0 (4000), 8B] got 4B: b3 77 a5 fc
RuntimeError: Expected 8 bytes from EEPROM, got 4
```

---

## 3. Hypotheses at the time

Since `CMD_READ_MEM` (`0x0FA0`, 8 bytes) should read 8 bytes straight from the board's EEPROM (`24C64N`) but still only returned exactly the same 4 bytes (`b3 77 a5 fc`) as `READ REG 2`, there are two main leads:

1. **Left-over answers in `EP 0x88`:** `CMD_INIT_FW_UPLOAD` or `CMD_UPLOAD_FW_CHUNK` in the `v1.2` firmware may put a 4-byte answer in `EP 0x88` that was never emptied, so that `CMD_READ_MEM` happens to read an old answer.
2. **A changed command protocol in `SLA5032-v1.2`:** the FX2LP firmware on the `2019A` board uses other opcodes/packet formats than the `libsigrok` driver from 2015, and therefore always returns the same 4-byte status/error word `b3 77 a5 fc` for unknown commands.

---

## 4. Next steps to test (action plan)

### Step 1: Run `probe_v12.py` after a clean power cycle
Unplug the SLA5032's USB cable for 2–3 seconds, plug it in again and run the script below (`scripts/probe_v12.py`). The script tests:
1. Emptying `EP 0x88` and `EP 0x86` right after a clean start.
2. `CMD_READ_MEM` at EEPROM address `0x0000` (where an FX2LP EEPROM always begins with `c2 61 29 b0 66` for `2961:66b0`) and `0x0FA0` **without any upload before it**.
3. Reading registers `0–3`.
4. Whether `CMD_INIT_FW_UPLOAD` (`0x01`) generates an answer on `EP 0x88`.
5. A read-only FX2LP vendor read (`0xC0`, `0xA0`, address `0x0000`) to see whether the 8051 firmware can be dumped directly over USB.

```python
import usb.core
import usb.util
import usb.backend.libusb1

VID = 0x2961
PID = 0x66B0

EP_COMMAND = 0x04
EP_DATA = 0x86
EP_REPLY = 0x88


def get_backend():
    try:
        import libusb_package
        backend = libusb_package.get_libusb1_backend()
        if backend is not None:
            return backend
    except ImportError:
        pass
    return usb.backend.libusb1.get_backend()


def drain_ep(dev, ep, label):
    drained = 0
    while True:
        try:
            data = bytes(dev.read(ep, 512, timeout=200))
            print(f"[DRAIN {label}] {len(data)}B: {data[:32].hex(' ')}")
            drained += 1
        except usb.core.USBError:
            break
    if drained == 0:
        print(f"[DRAIN {label}] empty")


def cmd_and_read(dev, label, tx_bytes):
    try:
        dev.write(EP_COMMAND, tx_bytes, timeout=1000)
        print(f"[TX {label}] {tx_bytes.hex(' ')}")
    except usb.core.USBError as exc:
        print(f"[TX {label}] FAILED: {exc}")
        return

    try:
        rx = bytes(dev.read(EP_REPLY, 512, timeout=500))
        print(f"[RX {label}] {len(rx)}B: {rx[:32].hex(' ')}")
    except usb.core.USBError as exc:
        print(f"[RX {label}] no reply / error: {exc}")


def main():
    backend = get_backend()
    dev = usb.core.find(idVendor=VID, idProduct=PID, backend=backend)
    if dev is None:
        raise RuntimeError("SLA5032 not found")

    dev.set_configuration()
    usb.util.claim_interface(dev, 0)

    try:
        print("=== 1. DRAIN ON CLEAN BOOT ===")
        drain_ep(dev, EP_REPLY, "EP 0x88")
        drain_ep(dev, EP_DATA, "EP 0x86")

        print("\n=== 2. EEPROM READ BEFORE ANY UPLOAD ===")
        cmd_and_read(dev, "READ_MEM 0x0000 (8B)", bytes([0x05, 0x00, 0x00, 0x08]))
        cmd_and_read(dev, "READ_MEM 0x0FA0 (8B)", bytes([0x05, 0x0F, 0xA0, 0x08]))

        print("\n=== 3. READ REGS 0..3 ===")
        for reg in range(4):
            cmd_and_read(dev, f"READ_REG {reg}", bytes([0x03, reg * 4, 4]))

        print("\n=== 4. CHECK IF CMD_INIT_FW_UPLOAD REPLIES ===")
        cmd_and_read(dev, "INIT_FW_UPLOAD", bytes([0x01]))

        print("\n=== 5. TEST FX2LP VENDOR READ 0xA0 (READ-ONLY) ===")
        try:
            ram = bytes(dev.ctrl_transfer(0xC0, 0xA0, 0x0000, 0x0000, 16, timeout=1000))
            print(f"[FX2LP 0xA0 @ 0x0000] {len(ram)}B: {ram.hex(' ')}")
        except usb.core.USBError as exc:
            print(f"[FX2LP 0xA0 @ 0x0000] FAILED: {exc}")
    finally:
        usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)


if __name__ == "__main__":
    main()
```

### Step 2: Decision tree from the result of `probe_v12.py`
* **If section 2 returns 8 bytes that begin with `c2 61 29 b0 66`:**
  `CMD_READ_MEM` works! Then the error in `upload2.log` was only left-over answers in `EP 0x88` from the upload. The next step is to empty `EP 0x88` (or read the answers after each `CMD_INIT_FW_UPLOAD` / `CMD_UPLOAD_FW_CHUNK`) and then run the unlock with `k0`/`k1` from `0x0FA0`.
* **If section 2 returns `b3 77 a5 fc` (4 bytes) at `0x0000` too:**
  The `SLA5032-v1.2` firmware has a changed command protocol.
* **If section 5 (`0xA0`) returns 16 bytes (e.g. `02 xx xx ...`):**
  The FX2LP's 8051 RAM can be dumped directly over USB! The next step is to dump the whole firmware (`0x0000–0x3FFF`) and disassemble the command handler for `EP 0x04` to see the exact opcodes of `v1.2`.
* **If `0xA0` is blocked and `CMD_READ_MEM` does not work:**
  Other ways are to read the EEPROM (`IC1`, `24C64N`) with an I2C clip/programmer or to record the USB traffic (Wireshark/USBPcap) from the manufacturer's official Windows software for `SLA5032-v1.2`.
