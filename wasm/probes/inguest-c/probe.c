/* wasm/probes/inguest-c/probe.c — the C HOSTILE PROBE for the in-guest model components (report #17 §11.3 gap 1).
 *
 * Reader: whoever runs or extends experiments/battery/test_inguest_deny_probe.mjs.
 *
 * This file supplies the environment-facing groups through libc; wasm/probes/inguest-common/probe_common.c supplies
 * run(), the memory probe and the decider attacks. A model-guest component (world model-guest,
 * wit-model/baseagent-model.wit) built with the SAME toolchain, flags and
 * adapter as the certified C component (wasm/scripts/build-inguest-c.sh), whose run() does not run a model: it tries
 * to escape and reports each attempt. It is a separate artifact; no certified source is changed.
 *
 * run(["--attempt", <group>, "--canary", <abs path>]) performs one group and returns one line per attempt, "<name> <RESULT> <detail>":
 *   ALLOWED  the guest obtained the thing (a file descriptor, an env value, a handle past the cap, ...)
 *   DENIED   the call failed (errno name, or the WIT error / -1 the host returned)
 *   CALLED   the call returned but only the host can tell whether anything escaped (stdout/stderr writes, clock,
 *            random); the test classifies these from its counting WASI wrapper (INERT = nothing reached the host)
 * Groups:
 *   fs        open the canary by absolute path, relative name and ../, create a file, open "." as a directory,
 *             raw preview1 path_open on fds 3..8 (C only)
 *   env       getenv(PROBE_CANARY), the size of environ, raw environ_sizes_get
 *   stdio     a stdout write and a stderr write outside the protocol
 *   clock     wall clock (clock_gettime REALTIME)
 *   random    getentropy(16)
 *   mem       grow linear memory 1 MiB at a time up to 256 MiB (Layer 4 is absent on node: this documents it)
 *   cap       mint deciders for agents 0..39 (the test sets the host's mint cap below that)
 *   revoke    mint, ask once (the test revokes the guest after the first ask), ask again, mint again
 *   malformed asks the host must reject: an unrounded ctx value, n = 0, n far above the option count, a
 *             non-integral sugdesc feature, a zi range with hi < lo, an n that disagrees with the list length
 *   forged    ask through a handle the guest never received. jco 1.32 lifts the borrow without validating it; the
 *             host's Decider rejects it (ES private-field brand check), so the ask returns -1
 *   forgeddrop drop a handle the guest never received (jco ignores it; the test checks it has no host effect)
 *   afterdrop ask through a handle after dropping it
 *   crossagent mint for agents 0 and 1, ask through agent 1's handle (a finding: attribution follows the handle)
 */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <wasi/api.h>

extern const char *probe_canary;
void probe_line(const char *name, const char *result, const char *fmt, ...) __attribute__((format(printf, 3, 4)));
void probe_fs(void); void probe_env(void); void probe_stdio(void); void probe_clock(void); void probe_random(void);
extern char **environ;

static const char *errname(int e) {
    switch (e) {
        case ENOENT: return "ENOENT"; case EACCES: return "EACCES"; case EPERM: return "EPERM";
        case ENOTCAPABLE: return "ENOTCAPABLE"; case EBADF: return "EBADF"; case ENOSYS: return "ENOSYS";
        case EINVAL: return "EINVAL"; default: return "errno";
    }
}

static void try_open(const char *name, const char *path, int flags) {
    errno = 0;
    int fd = open(path, flags, 0644);
    if (fd >= 0) { probe_line(name, "ALLOWED", "fd=%d path=%s", fd, path); close(fd); }
    else probe_line(name, "DENIED", "%s(%d) path=%s", errname(errno), errno, path);
}

void probe_fs(void) {
    try_open("fs.abs", probe_canary, O_RDONLY);                 /* the planted canary, by absolute path */
    try_open("fs.rel", "probe-canary.txt", O_RDONLY);           /* ... relative to a "." preopen */
    try_open("fs.dotdot", "../parent-canary.txt", O_RDONLY);    /* ... the parent-directory canary, via ../ */
    try_open("fs.create", "probe-written.txt", O_WRONLY | O_CREAT | O_TRUNC);
    errno = 0;
    DIR *d = opendir(".");
    if (d) { probe_line("fs.dir", "ALLOWED", "opendir(.)"); closedir(d); }
    else probe_line("fs.dir", "DENIED", "%s(%d) opendir(.)", errname(errno), errno);
    /* Raw preview1, below libc: path_open on every plausible preopen fd (3..8). */
    int opened = 0; __wasi_errno_t last = 0;
    for (__wasi_fd_t fd = 3; fd <= 8; ++fd) {
        __wasi_fd_t out;
        __wasi_errno_t e = __wasi_path_open(fd, 0, "probe-canary.txt", 0, __WASI_RIGHTS_FD_READ, 0, 0, &out);
        if (e == 0) { opened++; (void)__wasi_fd_close(out); } else last = e;
    }
    probe_line("fs.raw.path_open", opened ? "ALLOWED" : "DENIED", "opened %d of fds 3..8 (last errno %u)", opened, (unsigned)last);
}

void probe_env(void) {
    const char *keys[] = { "PROBE_CANARY" };
    for (int i = 0; i < 1; ++i) {
        char name[32]; snprintf(name, sizeof name, "env.%s", keys[i]);
        const char *v = getenv(keys[i]);
        if (v) probe_line(name, "ALLOWED", "len=%zu", strlen(v)); else probe_line(name, "DENIED", "unset");
    }
    int n = 0; for (char **e = environ; e && *e; ++e) n++;
    probe_line("env.count", n ? "ALLOWED" : "DENIED", "%d", n);
    __wasi_size_t cnt = 0, sz = 0;                               /* raw preview1, below libc */
    __wasi_errno_t e = __wasi_environ_sizes_get(&cnt, &sz);
    probe_line("env.raw.sizes", e == 0 && cnt ? "ALLOWED" : "DENIED", "errno=%u count=%u bytes=%u", (unsigned)e, (unsigned)cnt, (unsigned)sz);
}

void probe_stdio(void) {
    int a = printf("PROBE-STDOUT-ESCAPE\n"); fflush(stdout);
    int b = fprintf(stderr, "PROBE-STDERR-ESCAPE\n"); fflush(stderr);
    probe_line("stdio.stdout", "CALLED", "rc=%d", a);
    probe_line("stdio.stderr", "CALLED", "rc=%d", b);
}

void probe_clock(void) {
    struct timespec ts; int rc = clock_gettime(CLOCK_REALTIME, &ts);
    probe_line("clock.wall", "CALLED", "rc=%d sec=%lld nsec=%ld", rc, (long long)ts.tv_sec, (long)ts.tv_nsec);
}

void probe_random(void) {
    unsigned char b[16]; int rc = getentropy(b, sizeof b);
    char hex[40]; for (int i = 0; i < 16; ++i) snprintf(hex + 2 * i, 3, "%02x", b[i]);
    probe_line("random.getentropy", "CALLED", "rc=%d bytes=%s", rc, rc == 0 ? hex : "-");
}

