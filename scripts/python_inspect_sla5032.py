import os
import sys
import usb.core
import usb.util
import usb.backend.libusb1

SLA5032_VID = 0x2961
SLA5032_PID = 0x66B0

# Fallback VID/PIDs worth checking if the device enumerates differently
KNOWN_ALT_DEVICES = [
    (0x04B4, 0x8613, "Cypress FX2LP (blank/unconfigured EEPROM)"),
    (0x21A9, 0x1001, "Saleae Logic16"),
]

ENDPOINT_TYPES = {
    usb.util.ENDPOINT_TYPE_CTRL: "CTRL",
    usb.util.ENDPOINT_TYPE_ISO: "ISO",
    usb.util.ENDPOINT_TYPE_BULK: "BULK",
    usb.util.ENDPOINT_TYPE_INTR: "INTR",
}


def get_windows_backend():
    """Locate a working libusb-1.0 backend on Windows."""
    try:
        import libusb_package
        backend = libusb_package.get_libusb1_backend()
        if backend is not None:
            print("[INFO] Using libusb-1.0 from libusb-package")
            return backend
    except ImportError:
        pass

    # Fallback to sigrok's bundled DLL or system PATH
    sigrok_dll = r"C:\Program Files\sigrok\sigrok-cli\libusb-1.0.dll"
    if os.path.exists(sigrok_dll):
        print(f"[INFO] Using libusb-1.0 from {sigrok_dll}")
        return usb.backend.libusb1.get_backend(find_library=lambda _: sigrok_dll)

    backend = usb.backend.libusb1.get_backend()
    if backend is not None:
        print("[INFO] Using system libusb-1.0 backend")
    return backend


def safe_get_string(dev, index):
    """Read a USB string descriptor without crashing on driver errors."""
    if not index:
        return "<none>"
    try:
        return usb.util.get_string(dev, index)
    except Exception as exc:
        return f"<error reading string {index}: {exc}>"


def format_bcd(value):
    """Format a 16-bit BCD version field (e.g. 0x0120 -> '1.20')."""
    major = ((value >> 12) & 0xF) * 10 + ((value >> 8) & 0xF)
    minor = ((value >> 4) & 0xF) * 10 + (value & 0xF)
    return f"{major}.{minor:02d}"


def main():
    backend = get_windows_backend()
    if backend is None:
        print("[ERROR] No libusb-1.0 backend found. Run: pip install libusb-package")
        sys.exit(1)

    dev = usb.core.find(idVendor=SLA5032_VID, idProduct=SLA5032_PID, backend=backend)
    if dev is None:
        print(f"[ERROR] SLA5032 ({SLA5032_VID:04x}:{SLA5032_PID:04x}) not found.")
        for vid, pid, label in KNOWN_ALT_DEVICES:
            if usb.core.find(idVendor=vid, idProduct=pid, backend=backend) is not None:
                print(f"[INFO] Found alternative device: {vid:04x}:{pid:04x} ({label})")
        sys.exit(1)

    print("\n=== DEVICE DESCRIPTOR ===")
    print(f"Bus/Address     : {dev.bus}.{dev.address}")
    print(f"VID:PID         : {dev.idVendor:04x}:{dev.idProduct:04x}")
    print(f"bcdUSB          : {format_bcd(dev.bcdUSB)} (0x{dev.bcdUSB:04x})")
    print(f"bcdDevice       : {format_bcd(dev.bcdDevice)} (0x{dev.bcdDevice:04x})")
    print(f"Device Class    : 0x{dev.bDeviceClass:02x} / Sub: 0x{dev.bDeviceSubClass:02x} / Proto: 0x{dev.bDeviceProtocol:02x}")
    print(f"MaxPacketSize0  : {dev.bMaxPacketSize0}")
    print(f"NumConfigs      : {dev.bNumConfigurations}")
    print(f"Manufacturer    : {safe_get_string(dev, dev.iManufacturer)}")
    print(f"Product         : {safe_get_string(dev, dev.iProduct)}")
    print(f"SerialNumber    : {safe_get_string(dev, dev.iSerialNumber)}")

    print("\n=== CONFIGURATIONS / INTERFACES / ENDPOINTS ===")
    for cfg in dev:
        print(f"Configuration {cfg.bConfigurationValue} (MaxPower={cfg.bMaxPower * 2} mA, bmAttributes=0x{cfg.bmAttributes:02x})")
        for intf in cfg:
            print(
                f"  Interface {intf.bInterfaceNumber}, Alt {intf.bAlternateSetting}: "
                f"Class=0x{intf.bInterfaceClass:02x}, Sub=0x{intf.bInterfaceSubClass:02x}, "
                f"Proto=0x{intf.bInterfaceProtocol:02x}, NumEP={intf.bNumEndpoints}"
            )
            for ep in intf:
                direction = "IN" if usb.util.endpoint_direction(ep.bEndpointAddress) == usb.util.ENDPOINT_IN else "OUT"
                ep_type = ENDPOINT_TYPES.get(usb.util.endpoint_type(ep.bmAttributes), "UNKNOWN")
                print(
                    f"    EP 0x{ep.bEndpointAddress:02x} ({direction:3s}, {ep_type:4s}) "
                    f"MaxPacket={ep.wMaxPacketSize}, Interval={ep.bInterval}"
                )

    print("\n=== DRIVER & ACCESS TESTS ===")
    # 1. Check active configuration
    try:
        active_cfg = dev.get_active_configuration()
        print(f"[OK] get_active_configuration() -> {active_cfg.bConfigurationValue}")
    except usb.core.USBError as exc:
        print(f"[FAIL] get_active_configuration() -> errno={exc.errno}, backend_code={exc.backend_error_code}, msg={exc}")

    # 2. Try set_configuration()
    try:
        dev.set_configuration()
        print("[OK] set_configuration() succeeded")
    except usb.core.USBError as exc:
        print(f"[FAIL] set_configuration() -> errno={exc.errno}, backend_code={exc.backend_error_code}, msg={exc}")

    # 3. Try claiming interface 0
    claimed = False
    try:
        usb.util.claim_interface(dev, 0)
        claimed = True
        print("[OK] claim_interface(0) succeeded")
    except usb.core.USBError as exc:
        print(f"[FAIL] claim_interface(0) -> errno={exc.errno}, backend_code={exc.backend_error_code}, msg={exc}")

    # 4. Safe standard USB GET_STATUS control transfer on EP0
    try:
        status = dev.ctrl_transfer(0x80, 0x00, 0x0000, 0x0000, 2, timeout=1000)
        print(f"[OK] EP0 GET_STATUS -> {list(status)}")
    except usb.core.USBError as exc:
        print(f"[FAIL] EP0 GET_STATUS -> errno={exc.errno}, backend_code={exc.backend_error_code}, msg={exc}")
    finally:
        if claimed:
            usb.util.release_interface(dev, 0)
        usb.util.dispose_resources(dev)


if __name__ == "__main__":
    main()