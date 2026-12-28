"""Small recursive-descent 8051 disassembler with Cypress FX2 register names.

Usage: python dis8051.py fx2_code.bin > fx2_code.asm
"""
import sys

SFR = {0x80: "IOA", 0x81: "SP", 0x82: "DPL", 0x83: "DPH", 0x84: "DPL1", 0x85: "DPH1",
       0x86: "DPS", 0x87: "PCON", 0x88: "TCON", 0x89: "TMOD", 0x8A: "TL0", 0x8B: "TL1",
       0x8C: "TH0", 0x8D: "TH1", 0x8E: "CKCON", 0x90: "IOB", 0x91: "EXIF", 0x92: "MPAGE",
       0x98: "SCON0", 0x99: "SBUF0", 0x9A: "AUTOPTRH1", 0x9B: "AUTOPTRL1",
       0x9D: "AUTOPTRH2", 0x9E: "AUTOPTRL2", 0xA0: "IOC", 0xA8: "IE",
       0xAA: "EP2468STAT", 0xAB: "EP24FIFOFLGS", 0xAC: "EP68FIFOFLGS",
       0xAF: "AUTOPTRSETUP", 0xB0: "IOD", 0xB1: "IOE", 0xB2: "OEA", 0xB3: "OEB",
       0xB4: "OEC", 0xB5: "OED", 0xB6: "OEE", 0xB8: "IP", 0xBA: "EP01STAT",
       0xBB: "GPIFTRIG", 0xC0: "SCON1", 0xC1: "SBUF1", 0xC8: "T2CON", 0xCA: "RCAP2L",
       0xCB: "RCAP2H", 0xCC: "TL2", 0xCD: "TH2", 0xD0: "PSW", 0xD8: "EICON",
       0xE0: "ACC", 0xE8: "EIE", 0xF0: "B", 0xF8: "EIP"}

XREG = {0xE600: "CPUCS", 0xE601: "IFCONFIG", 0xE602: "PINFLAGSAB", 0xE603: "PINFLAGSCD",
        0xE604: "FIFORESET", 0xE60B: "REVCTL", 0xE610: "EP1OUTCFG", 0xE611: "EP1INCFG",
        0xE612: "EP2CFG", 0xE613: "EP4CFG", 0xE614: "EP6CFG", 0xE615: "EP8CFG",
        0xE618: "EP2FIFOCFG", 0xE619: "EP4FIFOCFG", 0xE61A: "EP6FIFOCFG", 0xE61B: "EP8FIFOCFG",
        0xE620: "EP2AUTOINLENH", 0xE621: "EP2AUTOINLENL", 0xE624: "EP6AUTOINLENH",
        0xE625: "EP6AUTOINLENL", 0xE648: "INPKTEND", 0xE649: "OUTPKTEND",
        0xE65C: "USBIE", 0xE65D: "USBIRQ", 0xE65E: "EPIE", 0xE65F: "EPIRQ",
        0xE668: "INTSETUP", 0xE670: "PORTACFG", 0xE671: "PORTCCFG", 0xE672: "PORTECFG",
        0xE678: "I2CS", 0xE679: "I2DAT", 0xE67A: "I2CTL", 0xE680: "USBCS",
        0xE683: "FNADDR", 0xE68A: "EP0BCH", 0xE68B: "EP0BCL", 0xE68D: "EP1OUTBC",
        0xE68F: "EP1INBC", 0xE690: "EP2BCH", 0xE691: "EP2BCL", 0xE694: "EP4BCH",
        0xE695: "EP4BCL", 0xE698: "EP6BCH", 0xE699: "EP6BCL", 0xE69C: "EP8BCH",
        0xE69D: "EP8BCL", 0xE6A0: "EP0CS", 0xE6A1: "EP1OUTCS", 0xE6A2: "EP1INCS",
        0xE6A3: "EP2CS", 0xE6A4: "EP4CS", 0xE6A5: "EP6CS", 0xE6A6: "EP8CS",
        0xE6A7: "EP2FIFOFLGS", 0xE6A8: "EP4FIFOFLGS", 0xE6A9: "EP6FIFOFLGS",
        0xE6AA: "EP8FIFOFLGS", 0xE6B3: "SUDPTRH", 0xE6B4: "SUDPTRL", 0xE6B5: "SUDPTRCTL",
        0xE6B8: "SETUPDAT", 0xE6C0: "GPIFWFSELECT", 0xE6C1: "GPIFIDLECS",
        0xE6C2: "GPIFIDLECTL", 0xE6C3: "GPIFCTLCFG", 0xE6C6: "FLOWSTATE",
        0xE740: "EP0BUF", 0xE780: "EP1OUTBUF", 0xE7C0: "EP1INBUF",
        0xF000: "EP2FIFOBUF", 0xF400: "EP4FIFOBUF", 0xF800: "EP6FIFOBUF", 0xFC00: "EP8FIFOBUF"}
for i in range(1, 8):
    XREG.setdefault(0xE6B8 + i, f"SETUPDAT+{i}")


def d(a):
    return SFR.get(a, f"0x{a:02X}")


def bit(b):
    if b < 0x80:
        return f"0x{0x20 + b // 8:02X}.{b % 8}"
    return f"{d(b & 0xF8)}.{b % 8}"


def rel(pc, off):
    return pc + (off - 256 if off > 127 else off)


ALU = {0x2: "ADD", 0x3: "ADDC", 0x4: "ORL", 0x5: "ANL", 0x6: "XRL", 0x9: "SUBB"}


def decode(code, pc):
    """Return (length, text, targets, falls_through)."""
    op = code[pc]
    b1 = code[pc + 1] if pc + 1 < len(code) else 0
    b2 = code[pc + 2] if pc + 2 < len(code) else 0
    hi, lo = op >> 4, op & 0xF
    rn = f"R{op & 7}"
    ri = f"@R{op & 1}"
    if lo == 1:
        t = ((pc + 2) & 0xF800) | ((op >> 5) << 8) | b1
        return (2, f"{'ACALL' if op & 0x10 else 'AJMP'} L{t:04X}", [t], bool(op & 0x10))
    if op == 0x02:
        t = b1 << 8 | b2
        return 3, f"LJMP L{t:04X}", [t], False
    if op == 0x12:
        t = b1 << 8 | b2
        return 3, f"LCALL L{t:04X}", [t], True
    if op in (0x22, 0x32):
        return 1, "RET" if op == 0x22 else "RETI", [], False
    if op == 0x73:
        return 1, "JMP @A+DPTR", [], False
    if op == 0x80:
        t = rel(pc + 2, b1)
        return 2, f"SJMP L{t:04X}", [t], False
    cond = {0x40: "JC", 0x50: "JNC", 0x60: "JZ", 0x70: "JNZ"}
    if op in cond:
        t = rel(pc + 2, b1)
        return 2, f"{cond[op]} L{t:04X}", [t], True
    if op in (0x10, 0x20, 0x30):
        t = rel(pc + 3, b2)
        return 3, f"{ {0x10: 'JBC', 0x20: 'JB', 0x30: 'JNB'}[op]} {bit(b1)},L{t:04X}", [t], True
    if op == 0xB4:
        t = rel(pc + 3, b2)
        return 3, f"CJNE A,#0x{b1:02X},L{t:04X}", [t], True
    if op == 0xB5:
        t = rel(pc + 3, b2)
        return 3, f"CJNE A,{d(b1)},L{t:04X}", [t], True
    if op in (0xB6, 0xB7):
        t = rel(pc + 3, b2)
        return 3, f"CJNE {ri},#0x{b1:02X},L{t:04X}", [t], True
    if 0xB8 <= op <= 0xBF:
        t = rel(pc + 3, b2)
        return 3, f"CJNE {rn},#0x{b1:02X},L{t:04X}", [t], True
    if op == 0xD5:
        t = rel(pc + 3, b2)
        return 3, f"DJNZ {d(b1)},L{t:04X}", [t], True
    if 0xD8 <= op <= 0xDF:
        t = rel(pc + 2, b1)
        return 2, f"DJNZ {rn},L{t:04X}", [t], True
    if op == 0x90:
        v = b1 << 8 | b2
        name = XREG.get(v)
        return 3, f"MOV DPTR,#0x{v:04X}" + (f"   ; {name}" if name else ""), [], True
    if hi in ALU and lo >= 2:
        m = ALU[hi]
        if lo == 2 and hi in (4, 5, 6):
            return 2, f"{m} {d(b1)},A", [], True
        if lo == 3 and hi in (4, 5, 6):
            return 3, f"{m} {d(b1)},#0x{b2:02X}", [], True
        if lo == 4:
            return 2, f"{m} A,#0x{b1:02X}", [], True
        if lo == 5:
            return 2, f"{m} A,{d(b1)}", [], True
        if lo in (6, 7):
            return 1, f"{m} A,{ri}", [], True
        if lo >= 8:
            return 1, f"{m} A,{rn}", [], True
    simple = {0x00: "NOP", 0x03: "RR A", 0x04: "INC A", 0x13: "RRC A", 0x14: "DEC A",
              0x23: "RL A", 0x33: "RLC A", 0x83: "MOVC A,@A+PC", 0x84: "DIV AB",
              0x93: "MOVC A,@A+DPTR", 0xA3: "INC DPTR", 0xA4: "MUL AB", 0xB3: "CPL C",
              0xC3: "CLR C", 0xC4: "SWAP A", 0xD3: "SETB C", 0xD4: "DA A",
              0xE0: "MOVX A,@DPTR", 0xE4: "CLR A", 0xF0: "MOVX @DPTR,A", 0xF4: "CPL A"}
    if op in simple:
        return 1, simple[op], [], True
    one_dir = {0x05: "INC", 0x15: "DEC", 0xC0: "PUSH", 0xD0: "POP"}
    if op in one_dir:
        return 2, f"{one_dir[op]} {d(b1)}", [], True
    bitops = {0x72: "ORL C,{}", 0x82: "ANL C,{}", 0x92: "MOV {},C", 0xA0: "ORL C,/{}",
              0xA2: "MOV C,{}", 0xB0: "ANL C,/{}", 0xB2: "CPL {}", 0xC2: "CLR {}",
              0xD2: "SETB {}"}
    if op in bitops:
        return 2, bitops[op].format(bit(b1)), [], True
    if op == 0x74:
        return 2, f"MOV A,#0x{b1:02X}", [], True
    if op == 0x75:
        return 3, f"MOV {d(b1)},#0x{b2:02X}", [], True
    if op in (0x76, 0x77):
        return 2, f"MOV {ri},#0x{b1:02X}", [], True
    if 0x78 <= op <= 0x7F:
        return 2, f"MOV {rn},#0x{b1:02X}", [], True
    if op == 0x85:
        return 3, f"MOV {d(b2)},{d(b1)}", [], True
    if op in (0x86, 0x87):
        return 2, f"MOV {d(b1)},{ri}", [], True
    if 0x88 <= op <= 0x8F:
        return 2, f"MOV {d(b1)},{rn}", [], True
    if op in (0xA6, 0xA7):
        return 2, f"MOV {ri},{d(b1)}", [], True
    if 0xA8 <= op <= 0xAF:
        return 2, f"MOV {rn},{d(b1)}", [], True
    if op in (0x06, 0x07):
        return 1, f"INC {ri}", [], True
    if 0x08 <= op <= 0x0F:
        return 1, f"INC {rn}", [], True
    if op in (0x16, 0x17):
        return 1, f"DEC {ri}", [], True
    if 0x18 <= op <= 0x1F:
        return 1, f"DEC {rn}", [], True
    if op == 0xC5:
        return 2, f"XCH A,{d(b1)}", [], True
    if op in (0xC6, 0xC7):
        return 1, f"XCH A,{ri}", [], True
    if 0xC8 <= op <= 0xCF:
        return 1, f"XCH A,{rn}", [], True
    if op in (0xD6, 0xD7):
        return 1, f"XCHD A,{ri}", [], True
    if op in (0xE2, 0xE3):
        return 1, f"MOVX A,{ri}", [], True
    if op == 0xE5:
        return 2, f"MOV A,{d(b1)}", [], True
    if op in (0xE6, 0xE7):
        return 1, f"MOV A,{ri}", [], True
    if 0xE8 <= op <= 0xEF:
        return 1, f"MOV A,{rn}", [], True
    if op in (0xF2, 0xF3):
        return 1, f"MOVX {ri},A", [], True
    if op == 0xF5:
        return 2, f"MOV {d(b1)},A", [], True
    if op in (0xF6, 0xF7):
        return 1, f"MOV {ri},A", [], True
    if 0xF8 <= op <= 0xFF:
        return 1, f"MOV {rn},A", [], True
    return 1, f"DB 0x{op:02X}   ; invalid", [], False


def main():
    code = open(sys.argv[1], "rb").read()
    entries = [0x0000] + [v for v in range(0x03, 0x6B, 8)] + [int(x, 16) for x in sys.argv[2:]]
    insns, labels, todo = {}, set(), list(entries)
    while todo:
        pc = todo.pop()
        while 0 <= pc < len(code) and pc not in insns:
            n, text, targets, ft = decode(code, pc)
            insns[pc] = (n, text)
            for t in targets:
                labels.add(t)
                todo.append(t)
            if not ft:
                break
            pc += n
    out, pc = [], 0
    while pc < len(code):
        if pc in insns:
            n, text = insns[pc]
            if pc in labels:
                out.append(f"\nL{pc:04X}:")
            raw = code[pc:pc + n].hex(" ")
            out.append(f"  {pc:04X}: {raw:<9} {text}")
            pc += n
        else:
            start = pc
            while pc < len(code) and pc not in insns and pc - start < 16:
                pc += 1
            chunk = code[start:pc]
            asc = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
            out.append(f"  {start:04X}: DB {chunk.hex(' ')}   ; {asc}")
    print("\n".join(out))
    print(f"; {len(insns)} instructions decoded", file=sys.stderr)


if __name__ == "__main__":
    main()
