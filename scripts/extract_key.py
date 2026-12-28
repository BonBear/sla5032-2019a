"""Extract the SLA5032 FPGA unlock key (and bitstream) from a USBPcap capture.

Record a capture with USBPcap/Wireshark while the vendor software starts the
analyzer, save it as .pcapng or .pcap, then run:

    python extract_key.py capture.pcapng

Prints every register write/read and EEPROM read sent to the analyzer, the
values written to registers 16/17 (the unlock key, k0/k1), and saves the FPGA
bitstream the vendor software uploaded as vendor_bitstream.bin.
No third-party packages are needed.
"""
import struct
import sys

EP_CMD, EP_REPLY = 0x04, 0x88
BULK = 3
CMD_NAMES = {1: "INIT_FW_UPLOAD", 2: "UPLOAD_FW_CHUNK", 3: "READ_REG",
             4: "WRITE_REG", 5: "READ_MEM", 7: "READ_DATA"}


def packets(path):
    """Yield raw link-layer frames from a pcap or pcapng file."""
    data = open(path, "rb").read()
    magic = data[:4]
    if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):  # pcap LE
        off = 24
        while off + 16 <= len(data):
            incl = struct.unpack_from("<I", data, off + 8)[0]
            yield data[off + 16:off + 16 + incl]
            off += 16 + incl
    elif magic == b"\x0a\x0d\x0d\x0a":  # pcapng
        off = 0
        while off + 12 <= len(data):
            btype, blen = struct.unpack_from("<II", data, off)
            if blen < 12:
                break
            if btype == 6:  # Enhanced Packet Block
                caplen = struct.unpack_from("<I", data, off + 20)[0]
                yield data[off + 28:off + 28 + caplen]
            elif btype == 3:  # Simple Packet Block
                yield data[off + 12:off + blen - 4]
            off += blen
    else:
        sys.exit("Unknown file format (expected .pcap or .pcapng)")


def usbpcap(frames):
    """Yield (endpoint, transfer_type, is_completion, payload) per USBPcap frame."""
    for f in frames:
        if len(f) < 27:
            continue
        hlen = struct.unpack_from("<H", f, 0)[0]
        info, endpoint, transfer = f[16], f[21], f[22]
        yield endpoint, transfer, bool(info & 1), f[hlen:]


def main(path):
    keys = {}
    bitstream = bytearray()
    pending = None  # last command that expects a reply on EP_REPLY
    for ep, transfer, completion, payload in usbpcap(packets(path)):
        if transfer != BULK or not payload:
            continue
        if ep == EP_CMD and not completion:
            cmd = payload[0]
            name = CMD_NAMES.get(cmd, f"CMD_{cmd}")
            if cmd == 1:
                bitstream.clear()
                print("INIT_FW_UPLOAD")
            elif cmd == 2:
                bitstream += payload[2:2 + payload[1]]
            elif cmd == 4 and len(payload) >= 7:
                reg, val = payload[1] // 4, struct.unpack(">I", payload[3:7])[0]
                print(f"WRITE_REG  reg{reg:<3d} = {val:08X}")
                if reg in (16, 17):
                    keys[reg] = val
            elif cmd == 3:
                pending = f"READ_REG   reg{payload[1] // 4:<3d}"
            elif cmd == 5:
                pending = f"READ_MEM   @{(payload[1] << 8) | payload[2]} len {payload[3]}"
            else:
                print(name, payload[:8].hex(" "))
        elif ep == EP_REPLY and completion and pending:
            print(f"{pending} -> {payload.hex(' ')}")
            pending = None

    if bitstream:
        print(f"\nBitstream uploaded: {len(bitstream)} bytes, saved to vendor_bitstream.bin")
        open("vendor_bitstream.bin", "wb").write(bitstream)
    if 16 in keys:
        print(f"\n*** UNLOCK KEY: k0 = {keys[16]:08X}, k1 = {keys.get(17, 0):08X} ***")
    else:
        print("\nNo write to register 16 found - was the capture started before the vendor software connected?")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
