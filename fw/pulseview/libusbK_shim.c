/* Lets sigrok-cli and PulseView for Windows (static libusb 1.0.20-rc3) talk to the SLA5032 through WinUSB.
 *
 * That libusb turns on the pipe policy RAW_IO for every endpoint. With RAW_IO Windows only accepts reads that are a multiple of the
 * packet size (512), so sigrok's 4-byte register reads fail with "Incorrect function". libusb loads "libusbK" by name and
 * therefore finds this DLL first when it lies next to the program. For a device with the WinUSB driver everything is passed on to Windows' own
 * winusb.dll, except the RAW_IO setting. Other drivers go to the real libusbK.dll in System32, which only exists if such a driver was installed.
 *
 * It also empties the data pipe before each read-out. A program that is stopped in the middle of a read-out leaves data in the FX2, and
 * sigrok would silently take it for the start of the next capture, shifting everything after it.
 */
#include <windows.h>
#define EXPORT __declspec(dllexport)
#define FN_SET_PIPE_POLICY 22           /* KUSB_FNID_SetPipePolicy */
#define FN_READ_PIPE 24                 /* KUSB_FNID_ReadPipe */
#define FN_WRITE_PIPE 25                /* KUSB_FNID_WritePipe */
#define RAW_IO 7
#define PIPE_TRANSFER_TIMEOUT 3
#define EP_CMD 0x04
#define EP_DATA 0x86
#define DRIVERS 8
#define DRV_WINUSB 2                    /* KUSB_DRVID_WINUSB */

typedef BOOL (WINAPI *policy_t)(HANDLE, UCHAR, ULONG, ULONG, PVOID);
typedef BOOL (WINAPI *getproc_t)(PVOID *, INT, INT);
typedef VOID (WINAPI *version_t)(PVOID);

typedef BOOL (WINAPI *pipe_t)(HANDLE, UCHAR, PUCHAR, ULONG, PULONG, LPOVERLAPPED);

static policy_t real_policy[DRIVERS];
static pipe_t real_read[DRIVERS], real_write[DRIVERS];

static BOOL command(int n, HANDLE h, const UCHAR *c, ULONG len)
{
    ULONG done = 0;
    return real_write[n](h, EP_CMD, (PUCHAR)c, len, &done, NULL);
}

static BOOL set_reg(int n, HANDLE h, UCHAR reg, ULONG v)
{
    UCHAR c[7];
    c[0] = 4; c[1] = reg * 4; c[2] = 4; c[3] = (UCHAR)(v >> 24); c[4] = (UCHAR)(v >> 16); c[5] = (UCHAR)(v >> 8); c[6] = (UCHAR)v;
    return command(n, h, c, sizeof c);
}

/* The FX2 only sends whole packets, so a part of a packet can also be left, which cannot be read. Therefore: let the FPGA fill the FX2
 * completely, which ends at a packet border, stop it with a rewind, and read what is there one packet at a time. (Longer reads do not
 * work here: they never complete and end with a timeout although more is waiting.) */
static void empty_data_pipe(int n, HANDLE h)
{
    static const UCHAR ifconfig[2] = { 7, 3 };
    static UCHAR trash[512];
    ULONG ms = 50, forever = 0, got;
    int i;
    if (!real_policy[n] || !real_read[n] || !real_write[n]) return;
    if (!command(n, h, ifconfig, sizeof ifconfig)) return;
    set_reg(n, h, 3, 0x300000);
    set_reg(n, h, 5, 0x08); set_reg(n, h, 5, 0x28); set_reg(n, h, 5, 0x38);     /* rewind, start sending */
    Sleep(10);
    set_reg(n, h, 5, 0x08); set_reg(n, h, 5, 0x28);                             /* rewind, which stops it */
    Sleep(5);
    if (!real_policy[n](h, EP_DATA, PIPE_TRANSFER_TIMEOUT, sizeof ms, &ms)) return;
    for (i = 0; i < 64; i++) {
        got = 0;
        if (!real_read[n](h, EP_DATA, trash, sizeof trash, &got, NULL)) break;
    }
    /* A read that ends with a timeout makes the PC expect an even packet (DATA0) next, but the FX2 keeps its own count, and an unexpected
     * packet is silently dropped. One extra packet puts both in step, whether it arrives (then nothing was wrong) or is dropped. */
    set_reg(n, h, 3, 256); set_reg(n, h, 5, 0x38);
    got = 0; real_read[n](h, EP_DATA, trash, sizeof trash, &got, NULL);
    set_reg(n, h, 5, 0x08); set_reg(n, h, 5, 0x28);
    real_policy[n](h, EP_DATA, PIPE_TRANSFER_TIMEOUT, sizeof forever, &forever);
}

#define WRAP(n) static BOOL WINAPI policy##n(HANDLE h, UCHAR pipe, ULONG type, ULONG len, PVOID v) \
    { return type == RAW_IO ? TRUE : real_policy[n](h, pipe, type, len, v); }
WRAP(0) WRAP(1) WRAP(2) WRAP(3) WRAP(4) WRAP(5) WRAP(6) WRAP(7)
static const policy_t wrapped[DRIVERS] = { policy0, policy1, policy2, policy3, policy4, policy5, policy6, policy7 };

/* sigrok rewinds (register 5, bit 5 goes from 0 to 1) once per read-out, then sends the command 7, 3 before each part of 6 MB.
 * Only the first of them may empty the pipe, because that starts from the beginning again. */
static BOOL rewound, bit5;

static void before_write(int n, HANDLE h, UCHAR pipe, const UCHAR *b, ULONG len)
{
    if (pipe != EP_CMD) return;
    if (len == 7 && b[0] == 4 && b[1] == 5 * 4) {
        BOOL now = (b[6] >> 5) & 1;
        if (now && !bit5) rewound = TRUE;
        bit5 = now;
    } else if (len == 2 && b[0] == 7 && b[1] == 3 && rewound) {
        rewound = FALSE;
        empty_data_pipe(n, h);
    }
}

#define WRAPW(n) static BOOL WINAPI write##n(HANDLE h, UCHAR pipe, PUCHAR b, ULONG len, PULONG done, LPOVERLAPPED o) \
    { before_write(n, h, pipe, b, len); return real_write[n](h, pipe, b, len, done, o); }
WRAPW(0) WRAPW(1) WRAPW(2) WRAPW(3) WRAPW(4) WRAPW(5) WRAPW(6) WRAPW(7)
static const pipe_t wrapped_write[DRIVERS] = { write0, write1, write2, write3, write4, write5, write6, write7 };

static FARPROC from(HMODULE *dll, const char *file, const char *name)
{
    char path[MAX_PATH + 16];
    if (!*dll) {
        UINT n = GetSystemDirectoryA(path, MAX_PATH);
        if (!n || n >= MAX_PATH) return NULL;
        lstrcatA(path, file);
        *dll = LoadLibraryA(path);
    }
    return *dll ? GetProcAddress(*dll, name) : NULL;
}

static FARPROC real(const char *name)
{
    static HMODULE dll;
    return from(&dll, "\\libusbK.dll", name);
}

/* WinUSB's functions by libusbK's numbers (KUSB_FNID_...); NULL where WinUSB has none */
static FARPROC winusb(int function)
{
    static HMODULE dll;
    static const char *const names[] = {
        NULL, "WinUsb_Free", NULL, NULL, NULL, NULL, "WinUsb_GetDescriptor", "WinUsb_ControlTransfer", "WinUsb_SetPowerPolicy", "WinUsb_GetPowerPolicy",
        NULL, NULL, NULL, "WinUsb_Initialize", NULL, "WinUsb_GetAssociatedInterface", NULL, "WinUsb_QueryInterfaceSettings",
        "WinUsb_QueryDeviceInformation", "WinUsb_SetCurrentAlternateSetting", "WinUsb_GetCurrentAlternateSetting", "WinUsb_QueryPipe",
        "WinUsb_SetPipePolicy", "WinUsb_GetPipePolicy", "WinUsb_ReadPipe", "WinUsb_WritePipe", "WinUsb_ResetPipe", "WinUsb_AbortPipe", "WinUsb_FlushPipe",
        NULL, NULL, NULL, "WinUsb_GetOverlappedResult" };
    if (function < 0 || function >= (int)(sizeof names / sizeof names[0]) || !names[function]) return NULL;
    return from(&dll, "\\winusb.dll", names[function]);
}

EXPORT VOID WINAPI LibK_GetVersion(PVOID version)
{
    version_t f = (version_t)real("LibK_GetVersion");
    if (f) f(version);
}

EXPORT BOOL WINAPI LibK_GetProcAddress(PVOID *address, INT driver, INT function)
{
    if (driver == DRV_WINUSB) {
        *address = (PVOID)winusb(function);
        if (!*address) return FALSE;
    } else {
        getproc_t f = (getproc_t)real("LibK_GetProcAddress");
        *address = NULL;
        if (!f || !f(address, driver, function)) return FALSE;
    }
    if (driver < 0 || driver >= DRIVERS) return TRUE;
    if (function == FN_SET_PIPE_POLICY) {
        real_policy[driver] = (policy_t)*address;
        *address = (PVOID)wrapped[driver];
    } else if (function == FN_READ_PIPE) {
        real_read[driver] = (pipe_t)*address;
    } else if (function == FN_WRITE_PIPE) {
        real_write[driver] = (pipe_t)*address;
        *address = (PVOID)wrapped_write[driver];
    }
    return TRUE;
}

BOOL WINAPI DllMain(HINSTANCE i, DWORD reason, LPVOID r) { return TRUE; }
