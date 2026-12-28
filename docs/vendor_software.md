> History: no longer needed. The analyzer works with our own bitstream, see the [README](../README.md).

# Step 1: get the manufacturer's software and extract the key

## A. Ask for the software

1. Open [message_to_the_seller.md](message_to_the_seller.md) and copy the text (English + Chinese).
2. Send it to the seller you bought the analyzer from (AliExpress/Taobao/eBay chat). If you bought it through Taobao or an agent: Sysclk's own shop is `sysclk.taobao.com`.
3. Attach the pictures `images/box.jpg` and `images/pcb.jpg`.
4. Only download the software from the link the seller sends. Put the file in an **empty folder of its own** and scan it with Windows Defender (right click → *Scan with Microsoft Defender*) before you install it.

## B. If the software works right away

The manufacturer's program probably installs its own USB driver. It replaces the libusb-win32 driver that PulseView uses. That is fine: you can always change back with Zadig (`C:\Program Files\sigrok\PulseView\zadig.exe`, choose *2961:66B0* → *libusb-win32*).

If you would rather use PulseView/sigrok (a better program, protocol decoders), go on with C.

## C. Record the USB traffic and extract the key

1. **Install Wireshark with USBPcap** (needs administrator rights, and a restart afterwards):
   ```powershell
   winget install WiresharkFoundation.Wireshark
   ```
   Tick **"Install USBPcap"** in the installer.
2. **Restart the computer.**
3. **Unplug the analyzer.**
4. Start Wireshark and double-click **USBPcap1** (or the USBPcap device that the analyzer is on: try USBPcap1, 2, 3 …).
5. **Plug in the analyzer** and **start Sysclk's program**. Wait until the program says that the device is connected, and preferably make a short capture.
6. Stop the recording in Wireshark (red square) and save it: *File → Save As* → `vendor_capture.pcapng`.
7. Run:
   ```powershell
   python scripts\extract_key.py vendor_capture.pcapng
   ```
   At the bottom it says `*** UNLOCK KEY: k0 = ..., k1 = ... ***`. The script also saves the bitstream that the manufacturer's program sent, in `vendor_bitstream.bin`.
8. Test the key with `scripts/sla5032_keytest.py`.

## Tips

- If `extract_key.py` finds no key: the recording probably started too late, or the wrong USBPcap device was chosen. Try again with another USBPcap device.
- Keep the installation folder too (e.g. `C:\Program Files (x86)\SLA5032\bin\`). It may contain a newer `top.bit` for revision 2019A.
