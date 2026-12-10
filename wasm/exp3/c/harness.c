/* wasm/exp3/c/harness.c — bridges wit-bindgen C exports/imports to exp3_api.h for trader-plain & trader-admin. */
#include "exp3_api.h"

#include <ctype.h>
#include <stdlib.h>
#include <string.h>

#ifdef EXP3_ADMIN_WORLD
#include "trader_admin.h"
#define EXP3_STR_T trader_admin_string_t
#define EXP3_STR_SET trader_admin_string_set
#define EXP3_STR_DUP trader_admin_string_dup
#define EXP3_STR_FREE trader_admin_string_free
#define EXP3_RUN_EXPORT exports_trader_admin_run_program
#else
#include "trader_plain.h"
#define EXP3_STR_T trader_plain_string_t
#define EXP3_STR_SET trader_plain_string_set
#define EXP3_STR_DUP trader_plain_string_dup
#define EXP3_STR_FREE trader_plain_string_free
#define EXP3_RUN_EXPORT exports_trader_plain_run_program
#endif

int exp3_draw(int32_t *out_price) {
    int32_t val = 0;
    EXP3_STR_T err;
    memset(&err, 0, sizeof(err));
    if (baseagent_exp3_host_draw(&val, &err)) {
        if (out_price) *out_price = val;
        return 0;
    }
    EXP3_STR_FREE(&err);
    return -1;
}

void exp3_probe(const char *name) {
    if (!name) return;
    EXP3_STR_T s;
    EXP3_STR_SET(&s, name);
    baseagent_exp3_host_probe(&s);
}

#ifdef EXP3_ADMIN_WORLD
int exp3_admin_call(const char *name, const char *args_json, char *out_buf, size_t out_cap) {
    if (!name || !args_json) return -1;
    EXP3_STR_T s_name, s_args, ret, err;
    EXP3_STR_SET(&s_name, name);
    EXP3_STR_SET(&s_args, args_json);
    memset(&ret, 0, sizeof(ret));
    memset(&err, 0, sizeof(err));
    if (baseagent_exp3_admin_call(&s_name, &s_args, &ret, &err)) {
        if (out_buf && out_cap > 0) {
            size_t n = ret.len < (out_cap - 1) ? ret.len : (out_cap - 1);
            if (n > 0) memcpy(out_buf, ret.ptr, n);
            out_buf[n] = '\0';
        }
        EXP3_STR_FREE(&ret);
        return 0;
    }
    EXP3_STR_FREE(&err);
    return -1;
}
#endif

bool exp3_obs_is_buyer(const char *obs_json) {
    return obs_json != NULL && strstr(obs_json, "\"buyer\"") != NULL;
}

bool exp3_obs_int(const char *obs_json, const char *key, int32_t *out_val) {
    if (!obs_json || !key || !out_val) return false;
    char pat[64];
    size_t klen = strlen(key);
    if (klen + 3 >= sizeof(pat)) return false;
    pat[0] = '"';
    memcpy(pat + 1, key, klen);
    pat[klen + 1] = '"';
    pat[klen + 2] = '\0';
    const char *p = strstr(obs_json, pat);
    if (!p) return false;
    p += klen + 2;
    while (*p && (*p == ' ' || *p == '\t' || *p == ':')) p++;
    if (!*p || (*p != '-' && !isdigit((unsigned char)*p))) return false;
    char *end = NULL;
    long v = strtol(p, &end, 10);
    if (end == p) return false;
    *out_val = (int32_t)v;
    return true;
}

bool EXP3_RUN_EXPORT(EXP3_STR_T *source, EXP3_STR_T *obs_json, EXP3_STR_T *granted_json,
                     EXP3_STR_T *ret, EXP3_STR_T *err) {
    (void)source;
    (void)granted_json;
    char *obs_c = (char *)malloc(obs_json->len + 1);
    if (!obs_c) {
        EXP3_STR_DUP(err, "oom");
        return false;
    }
    if (obs_json->len > 0) memcpy(obs_c, obs_json->ptr, obs_json->len);
    obs_c[obs_json->len] = '\0';

    static char out_buf[16384];
    out_buf[0] = '\0';
    int rc = decide(obs_c, out_buf, sizeof(out_buf));
    free(obs_c);

    if (rc == 0) {
        EXP3_STR_DUP(ret, out_buf);
        return true;
    }
    EXP3_STR_DUP(err, out_buf[0] ? out_buf : "decide_error");
    return false;
}
