/* inject.exe <pid> <probe dll full path> <picture width> -- MEASUREMENT ONLY, never shipped (tools/perf/README.md).
   Loads perfprobe.dll into a running TEST COPY of a game and runs its ProbeInit there.  Prints "ProbeInit -> 0" on
   success; the exit code is ProbeInit's result. */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

int wmain(int argc, wchar_t **argv) {
    DWORD pid, code = 99, remote_base = 0;
    HANDLE proc, th;
    void *mem;
    SIZE_T len;
    HMODULE local;
    FARPROC init;
    if (argc < 4) {
        printf("usage: inject <pid> <probe dll full path> <picture width>\n");
        return 1;
    }
    pid = (DWORD)_wtoi(argv[1]);
    proc = OpenProcess(PROCESS_ALL_ACCESS, FALSE, pid);
    if (!proc) {
        printf("open failed %lu\n", GetLastError());
        return 2;
    }
    len = (wcslen(argv[2]) + 1) * 2;
    mem = VirtualAllocEx(proc, NULL, len, MEM_COMMIT, PAGE_READWRITE);
    WriteProcessMemory(proc, mem, argv[2], len, NULL);
    th = CreateRemoteThread(proc, NULL, 0,
                            (LPTHREAD_START_ROUTINE)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "LoadLibraryW"),
                            mem, 0, NULL);
    WaitForSingleObject(th, INFINITE);
    GetExitCodeThread(th, &remote_base);   /* the probe's base in the 32-bit game */
    CloseHandle(th);
    if (!remote_base) {
        printf("LoadLibrary failed\n");
        return 3;
    }
    local = LoadLibraryW(argv[2]);
    init = local != NULL ? GetProcAddress(local, "ProbeInit") : NULL;
    if (init == NULL) {
        printf("no ProbeInit\n");
        return 4;
    }
    th = CreateRemoteThread(proc, NULL, 0, (LPTHREAD_START_ROUTINE)((char *)init - (char *)local + remote_base),
                            (LPVOID)(INT_PTR)_wtoi(argv[3]), 0, NULL);
    WaitForSingleObject(th, INFINITE);
    GetExitCodeThread(th, &code);
    printf("ProbeInit -> %lu\n", code);
    return (int)code;
}
