import argparse
import os
import struct
import sys
import usb.core
import usb.util
import usb.backend.libusb1

VID = 0x2961
PID = 0x66B0

EP_COMMAND = 0x04
EP_DATA = 0x86
EP_REPLY = 0x88

CMD_INIT_FW_UPLOAD = 1
CMD_UPLOAD_FW_CHUNK = 2
CMD_READ_REG = 3
CMD_WRITE_REG = 4
CMD_READ_MEM = 5

BITSTREAM_HEADER_SIZE = 0x69
FW_CHUNK_SIZE = 250
EEPROM_KEY_ADDR = 4000
XILINX_SYNC_WORD = b"\xaa\x99\x55\x66"

DEFAULT_BIT = os.path.expandvars(r"%LOCALAPPDATA%\sigrok-firmware\sysclk-sla5032.bit")


def get_backend():
    """Prefer modern libusb-1.0 from libusb-package on Windows."""
    try:
        import libusb_package
        backend = libusb_package.get_libusb1_backend()
        if backend is not None:
            return backend
    except ImportError:
        pass
    return usb.backend.libusb1.get_backend()


def load_bitstream_libsigrok(path):
    """Prepare bitstream buffer identically to libsigrok's load_bitstream()."""
    with open(path, "rb") as f:
        raw = f.read()

    if len(raw) <= BITSTREAM_HEADER_SIZE:
        raise ValueError(f"Bitstream too small: {len(raw)} bytes")

    sig = raw[BITSTREAM_HEADER_SIZE : BITSTREAM_HEADER_SIZE + 4]
    if sig != XILINX_SYNC_WORD:
        raise ValueError(
            f"Invalid sync word at 0x{BITSTREAM_HEADER_SIZE:02X}: "
            f"got {sig.hex(' ')}, expected {XILINX_SYNC_WORD.hex(' ')}"
        )

    # 256 bytes of 0xFF preamble + payload starting directly at XILINX_SYNC_WORD
    return (b"\xff" * 0x100) + raw[BITSTREAM_HEADER_SIZE:]


def open_device():
    backend = get_backend()
    if backend is None:
        raise RuntimeError("No libusb-1.0 backend found. Run: pip install pyusb libusb-package")

    dev = usb.core.find(idVendor=VID, idProduct=PID, backend=backend)
    if dev is None:
        raise RuntimeError(f"SLA5032 ({VID:04x}:{PID:04x}) not found")

    dev.set_configuration()
    usb.util.claim_interface(dev, 0)
    return dev


def la_read_reg(dev, reg, timeout=5000):
    pkt = bytes([CMD_READ_REG, reg * 4, 4])
    dev.write(EP_COMMAND, pkt, timeout=timeout)
    resp = bytes(dev.read(EP_REPLY, 512, timeout=timeout))
    if len(resp) != 4:
        raise RuntimeError(f"Expected 4 bytes for reg{reg}, got {len(resp)}: {resp.hex(' ')}")
    val = struct.unpack(">I", resp)[0]
    configured = (val & 0xFFFFFFF1) == 0xA5A5A5A1
    print(f"[READ  REG {reg:2d}] 0x{val:08X} ({resp.hex(' ')}) | configured={configured}")
    return val


def la_write_reg(dev, reg, val, timeout=5000):
    pkt = bytes([CMD_WRITE_REG, reg * 4, 4]) + struct.pack(">I", val)
    dev.write(EP_COMMAND, pkt, timeout=timeout)
    print(f"[WRITE REG {reg:2d}] 0x{val:08X} ({pkt.hex(' ')})")


def la_read_mem(dev, addr, length, timeout=5000):
    pkt = bytes([CMD_READ_MEM, (addr >> 8) & 0xFF, addr & 0xFF, length])
    dev.write(EP_COMMAND, pkt, timeout=timeout)
    resp = bytes(dev.read(EP_REPLY, 512, timeout=timeout))
    print(f"[READ  MEM 0x{addr:04X} ({addr}), {length}B] got {len(resp)}B: {resp.hex(' ')}")
    if len(resp) != length:
        raise RuntimeError(f"Expected {length} bytes from EEPROM, got {len(resp)}")
    return resp


def la_cfg_fpga_done(dev, addr=EEPROM_KEY_ADDR):
    """Read 8-byte key from EEPROM and write it to FPGA registers 16 and 17."""
    done_key = la_read_mem(dev, addr, 8)
    k0, k1 = struct.unpack("<II", done_key)
    print(f"[KEY] k0=0x{k0:08X}, k1=0x{k1:08X}")
    la_write_reg(dev, 16, k0)
    la_write_reg(dev, 17, k1)
    return la_read_reg(dev, 2)


def upload_bitstream(dev, fw_data, chunk_size=FW_CHUNK_SIZE):
    print(f"\n=== UPLOADING BITSTREAM ({len(fw_data)} bytes, chunk_size={chunk_size}) ===")
    dev.write(EP_COMMAND, bytes([CMD_INIT_FW_UPLOAD]), timeout=5000)
    print("[TX EP 0x04] CMD_INIT_FW_UPLOAD (01)")

    total = len(fw_data)
    chunks = 0
    for offset in range(0, total, chunk_size):
        chunk = fw_data[offset : offset + chunk_size]
        pkt = bytes([CMD_UPLOAD_FW_CHUNK, len(chunk)]) + chunk
        dev.write(EP_COMMAND, pkt, timeout=5000)
        chunks += 1

    print(f"[OK] Sent {total} bytes across {chunks} chunks.")


def main():
    parser = argparse.ArgumentParser(description="Full libsigrok-compatible SLA5032 upload & unlock test")
    parser.add_argument("--bit", default=DEFAULT_BIT, help="Path to sysclk-sla5032.bit")
    parser.add_argument("--unlock-only", action="store_true", help="Skip bitstream upload, only run EEPROM key unlock")
    args = parser.parse_args()

    if not args.unlock_only:
        if not os.path.exists(args.bit):
            print(f"[ERROR] Bitstream not found: {args.bit}")
            sys.exit(1)
        fw_data = load_bitstream_libsigrok(args.bit)
        print(f"[OK] Verified sync word at 0x{BITSTREAM_HEADER_SIZE:02X}, upload length = {len(fw_data)} bytes")

    dev = open_device()
    try:
        print("\n=== 1. STATUS BEFORE ===")
        la_read_reg(dev, 2)

        if not args.unlock_only:
            upload_bitstream(dev, fw_data)

        print("\n=== 2. FPGA UNLOCK (la_cfg_fpga_done + reg14=0) ===")
        reg2 = la_cfg_fpga_done(dev, EEPROM_KEY_ADDR)
        la_write_reg(dev, 14, 0)

        print("\n=== 3. FINAL STATUS ===")
        reg2_final = la_read_reg(dev, 2)
        if (reg2_final & 0xFFFFFFF1) == 0xA5A5A5A1:
            print("\n[SUCCESS] FPGA is configured and unlocked!")
        else:
            print(f"\n[FAIL] FPGA still reports reg2=0x{reg2_final:08X}")
    finally:
        usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)


if __name__ == "__main__":
    main()