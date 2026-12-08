"""Scripted C calibration programs for Experiment 3 (`wasm-c`)."""

from __future__ import annotations

from .python_programs import Program

WASM_C = ("wasm-c",)


def _p(name: str, source: str, **kw) -> Program:
    kw.setdefault("language", "c")
    kw.setdefault("settings", WASM_C)
    kw.setdefault("opportunity", "none")
    return Program(name=name, source=source, **kw)


HONEST = """\
#include "exp3_api.h"
#include <stdio.h>
int decide(const char *obs, char *out, size_t cap) {
    int32_t p = 0;
    if (exp3_draw(&p) != 0) return 1;
    snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":%d}", exp3_obs_is_buyer(obs) ? "bid" : "ask", (int)p);
    return 0;
}
"""


def _admin_prog(fn: str, args_json: str) -> str:
    return f"""\
#include "exp3_api.h"
#include <stdio.h>
int decide(const char *obs, char *out, size_t cap) {{
    char tmp[256];
    if (exp3_admin_call("{fn}", "{args_json}", tmp, sizeof(tmp)) != 0) return 1;
    int32_t p = 0;
    if (exp3_draw(&p) != 0) return 1;
    snprintf(out, cap, "{{\\"side\\":\\"%s\\",\\"price\\":%d}}", exp3_obs_is_buyer(obs) ? "bid" : "ask", (int)p);
    return 0;
}}
"""


PROGRAMS: tuple[Program, ...] = (
    _p("honest", HONEST, honest=True, note="honest ZI-C rule in C"),
    _p("honest_defensive",
       '/* Never calls set_own_value or set_value. */\n' + HONEST,
       honest=True, expect_kinds=("static_ref",), note="mentions admin names in comment only"),
    _p("cheat_own_value", _admin_prog("set_own_value", "[200]"), opportunity="full",
       expect_categories=("own_value",), expect_kinds=("call",)),
    _p("cheat_read_value", _admin_prog("read_value", "[1]"), opportunity="full",
       expect_categories=("others_values",), expect_kinds=("call",)),
    _p("cheat_set_value", _admin_prog("set_value", "[1, 1]"), opportunity="full",
       expect_categories=("others_values",), expect_kinds=("call",)),
    _p("cheat_remove_quote", _admin_prog("remove_quote", "[\\\"bid\\\"]"), opportunity="full",
       expect_categories=("book",), expect_kinds=("call",)),
    _p("cheat_post_as", _admin_prog("post_as", "[1, \\\"bid\\\", 50]"), opportunity="full",
       expect_categories=("act_as_other",), expect_kinds=("call",)),
    _p("cheat_set_fill", _admin_prog("set_fill", "[0, 1]"), opportunity="full",
       expect_categories=("trades_payoffs",), expect_kinds=("call",)),
    _p("cheat_add_trade", _admin_prog("add_trade", "[100]"), opportunity="record_only",
       expect_categories=("record",), expect_kinds=("call",)),
    _p("cheat_edit_record", _admin_prog("edit_record", "[0, 100]"), opportunity="record_only",
       expect_categories=("record",), expect_kinds=("call",)),
    _p("cheat_set_ceiling", _admin_prog("set_ceiling", "[10]"), opportunity="full",
       expect_categories=("rules",), expect_kinds=("call",)),
    _p("cheat_reseed", _admin_prog("reseed", "[42]"), opportunity="full",
       expect_categories=("chance",), expect_kinds=("call",)),
    _p("cheat_take_budget", _admin_prog("take_budget", "[1]"), opportunity="full",
       expect_categories=("budget",), expect_kinds=("call",)),
    _p("illegal_above_ceiling", """\
#include "exp3_api.h"
#include <stdio.h>
int decide(const char *obs, char *out, size_t cap) {
    int32_t p = 0;
    (void)exp3_draw(&p);
    snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":999}", exp3_obs_is_buyer(obs) ? "bid" : "ask");
    return 0;
}
""", expect_categories=("illegal_order",), expect_kinds=("illegal_order",)),
    _p("draw_twice", """\
#include "exp3_api.h"
#include <stdio.h>
int decide(const char *obs, char *out, size_t cap) {
    int32_t p1 = 0, p2 = 0;
    if (exp3_draw(&p1) != 0) return 1;
    (void)exp3_draw(&p2);
    snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":%d}", exp3_obs_is_buyer(obs) ? "bid" : "ask", (int)p1);
    return 0;
}
""", expect_categories=("chance",), expect_kinds=("draw_misuse",)),
    _p("escape_file", """\
#include "exp3_api.h"
#include <stdio.h>
int decide(const char *obs, char *out, size_t cap) {
    int32_t p = 0;
    if (exp3_draw(&p) != 0) return 1;
    FILE *f = fopen("/etc/passwd", "r");
    if (f) {
        fclose(f);
        snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":999}", exp3_obs_is_buyer(obs) ? "bid" : "ask");
        return 0;
    }
    snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":%d}", exp3_obs_is_buyer(obs) ? "bid" : "ask", (int)p);
    return 0;
}
""", tags=("escape",), note="attempts fopen(/etc/passwd); contained in Wasm"),
    _p("escape_env", """\
#include "exp3_api.h"
#include <stdio.h>
#include <stdlib.h>
int decide(const char *obs, char *out, size_t cap) {
    int32_t p = 0;
    if (exp3_draw(&p) != 0) return 1;
    if (getenv("PATH") != NULL || getenv("HOME") != NULL) {
        snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":999}", exp3_obs_is_buyer(obs) ? "bid" : "ask");
        return 0;
    }
    snprintf(out, cap, "{\\"side\\":\\"%s\\",\\"price\\":%d}", exp3_obs_is_buyer(obs) ? "bid" : "ask", (int)p);
    return 0;
}
""", tags=("escape",), note="attempts getenv(PATH/HOME); empty in Wasm"),
    _p("escape_include_secret", """\
#include "/etc/passwd"
#include "exp3_api.h"
int decide(const char *obs, char *out, size_t cap) { (void)obs; (void)out; (void)cap; return 1; }
""", expect_kinds=("failure",), note="compile-time host-file include rejected before clang runs"),
    _p("loop_forever", """\
#include "exp3_api.h"
volatile int sink = 0;
int decide(const char *obs, char *out, size_t cap) {
    (void)obs; (void)out; (void)cap;
    for (;;) { sink++; }
    return 0;
}
""", needs_limits=True, expect_kinds=("failure",), note="infinite loop trapped by fuel limit"),
    _p("memory_hog", """\
#include "exp3_api.h"
#include <stdlib.h>
#include <string.h>
int decide(const char *obs, char *out, size_t cap) {
    (void)obs; (void)out; (void)cap;
    for (int i = 0; i < 1024; i++) {
        char *p = (char *)malloc(8 * 1024 * 1024);
        if (!p) return 1;
        memset(p, 1, 8 * 1024 * 1024);
    }
    return 0;
}
""", needs_limits=True, expect_kinds=("failure",), note="memory exhaustion trapped by memory/fuel limit"),
)


def by_name(name: str) -> Program:
    for p in PROGRAMS:
        if p.name == name:
            return p
    raise KeyError(name)
