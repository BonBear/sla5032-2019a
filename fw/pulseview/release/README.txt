SLA5032 (2019A) in PulseView
============================

A ready-made package for the Sysclk SLA5032 logic analyzer with a board marked
"SLA5032_2019A" and USB ID 2961:66B0. For 64-bit Windows. Tested on Windows 11.

DO NOT USE IT ON OTHER BOARD REVISIONS. Their pins are different, and the
bitstream would drive the wrong ones. The marking is on the circuit board.

Install
-------
1. Install sigrok-cli and PulseView (64-bit) from
   https://sigrok.org/wiki/Downloads, in the suggested folder
   C:\Program Files\sigrok. Choose the nightly builds. The versions that this
   package is tested with are written at the end.
2. Plug in the analyzer. Start Zadig, which comes with PulseView. Choose
   Options > List All Devices, then the device with USB ID 2961 66B0, then the
   driver WinUSB, and press Replace Driver (or Install Driver). Check the ID
   carefully: the wrong choice changes the driver of another device.
3. Unpack this zip file to a folder where it can stay.
4. Run Install.cmd. It makes a copy of sigrok in the folder "sigrok" here,
   with the file libusbK.dll beside the programs. The installed sigrok and
   Windows are not changed.

Use
---
Start PulseView-SLA5032.cmd. The ordinary PulseView shortcut does not work.
32 channels, up to 500 MS/s. sigrok rounds the number of samples down to a
multiple of 256.

Good to know
------------
- Windows may warn, since the files are not signed. The source code is at
  https://github.com/BonBear/sla5032-2019a
- The inputs have only been tested with 3.3 V. The threshold is about 1.5 V.
- Use short wires and several grounds for fast signals.
- The bitstream is loaded into the FPGA's working memory and is gone when USB
  is unplugged. Nothing is written to the analyzer's EEPROM.
- Never load the old sysclk-sla5032.bit from 2014 on a 2019A board.
- Remove: delete this folder.

Contents
--------
firmware\sysclk-sla5032.bit    our own bitstream for the FPGA
libusbK.dll                    makes sigrok's USB code work with WinUSB
Install.cmd, install.ps1       the installation
PulseView-SLA5032.cmd          starts PulseView
LICENSE.txt                    MIT. sigrok and PulseView are not included and
                               have their own licences.

@VERSIONS@
