/* ba_trace.c — implementation of the baseagent-trace/v1 JSON emitter. C11 + libc only. */
/* strdup() is POSIX.1-2008, not ISO C11; request it so a strict `-std=c11` build (e.g. gcc) still
 * declares it — otherwise it is implicitly declared int and the returned pointer is truncated. */
#define _POSIX_C_SOURCE 200809L
#include "ba_trace.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

/* --- a minimal growable byte buffer --------------------------------------------------------- */
typedef struct {
    char  *data;
    size_t len;
    size_t cap;
} buf;

static void buf_reserve(buf *b, size_t extra) {
    if (b->len + extra + 1 <= b->cap) return;
    size_t nc = b->cap ? b->cap : 256;
    while (nc < b->len + extra + 1) nc *= 2;
    b->data = (char *)realloc(b->data, nc);
    if (!b->data) abort();
    b->cap = nc;
}
static void buf_puts(buf *b, const char *s) {
    size_t n = strlen(s);
    buf_reserve(b, n);
    memcpy(b->data + b->len, s, n);
    b->len += n;
    b->data[b->len] = '\0';
}
static void buf_putc(buf *b, char c) {
    buf_reserve(b, 1);
    b->data[b->len++] = c;
    b->data[b->len] = '\0';
}
/* Emit a JSON number: integral values print without a decimal point (so cell/legend keys and
 * counts read cleanly), non-integral values print with %.6g. NaN/inf -> null (schema-safe). */
static void buf_num(buf *b, double v) {
    char tmp[64];
    if (isnan(v) || isinf(v)) { buf_puts(b, "null"); return; }
    if (v == floor(v) && fabs(v) < 9.0e15) snprintf(tmp, sizeof tmp, "%lld", (long long)v);
    else                                   snprintf(tmp, sizeof tmp, "%.6g", v);
    buf_puts(b, tmp);
}
/* Emit a JSON string literal (escapes the characters our labels/colors/kinds can contain). */
static void buf_json_str(buf *b, const char *s) {
    buf_putc(b, '"');
    for (; *s; ++s) {
        char c = *s;
        if (c == '"' || c == '\\') { buf_putc(b, '\\'); buf_putc(b, c); }
        else if (c == '\n')        { buf_puts(b, "\\n"); }
        else                        { buf_putc(b, c); }
    }
    buf_putc(b, '"');
}

/* --- a named series (aligned array of numbers) ---------------------------------------------- */
typedef struct {
    char *name;
    buf   arr;      /* JSON fragment: "v0,v1,v2" (no brackets) */
    int   count;
} series;

struct ba_trace {
    char   *model;
    long    seed;      int has_seed;
    int     gw, gh;    int has_grid;
    char   *cell_kind;

    buf     legend;    int legend_count;   /* fragments: "\"1\":{...},\"2\":{...}" */
    buf     frames;    int frame_count;    /* fragments: "{...},{...}"             */
    buf     cur_cells; int cur_cell_count; int in_frame; int cur_t;
    buf     cur_agents; int cur_agent_count;   /* [x,y] agent markers (spatial) */
    buf     cur_scalars; int cur_scalar_count;

    series *ser;       int ser_n; int ser_cap;

    buf     events;    int event_count;
};

ba_trace *ba_trace_new(const char *model) {
    ba_trace *t = (ba_trace *)calloc(1, sizeof(*t));
    if (!t) abort();
    t->model = strdup(model);
    return t;
}

void ba_trace_set_seed(ba_trace *t, long seed) { t->seed = seed; t->has_seed = 1; }
void ba_trace_set_grid(ba_trace *t, int w, int h) { t->gw = w; t->gh = h; t->has_grid = 1; }
void ba_trace_set_cell_kind(ba_trace *t, const char *kind) {
    free(t->cell_kind); t->cell_kind = strdup(kind);
}

void ba_trace_add_legend(ba_trace *t, int value, const char *label, const char *color) {
    if (t->legend_count) buf_putc(&t->legend, ',');
    char key[32]; snprintf(key, sizeof key, "%d", value);
    buf_json_str(&t->legend, key);
    buf_puts(&t->legend, ":{\"label\":");
    buf_json_str(&t->legend, label);
    buf_puts(&t->legend, ",\"color\":");
    buf_json_str(&t->legend, color);
    buf_putc(&t->legend, '}');
    t->legend_count++;
}

void ba_trace_begin_frame(ba_trace *t, int tt) {
    t->in_frame = 1; t->cur_t = tt;
    t->cur_cells.len = 0; if (t->cur_cells.data) t->cur_cells.data[0] = '\0';
    t->cur_cell_count = 0;
    t->cur_agents.len = 0; if (t->cur_agents.data) t->cur_agents.data[0] = '\0';
    t->cur_agent_count = 0;
    t->cur_scalars.len = 0; if (t->cur_scalars.data) t->cur_scalars.data[0] = '\0';
    t->cur_scalar_count = 0;
}

void ba_trace_frame_cell(ba_trace *t, int x, int y, double value) {
    if (t->cur_cell_count) buf_putc(&t->cur_cells, ',');
    buf_putc(&t->cur_cells, '[');
    buf_num(&t->cur_cells, x); buf_putc(&t->cur_cells, ',');
    buf_num(&t->cur_cells, y); buf_putc(&t->cur_cells, ',');
    buf_num(&t->cur_cells, value);
    buf_putc(&t->cur_cells, ']');
    t->cur_cell_count++;
}

void ba_trace_frame_agent(ba_trace *t, int x, int y) {
    if (t->cur_agent_count) buf_putc(&t->cur_agents, ',');
    buf_putc(&t->cur_agents, '[');
    buf_num(&t->cur_agents, x); buf_putc(&t->cur_agents, ',');
    buf_num(&t->cur_agents, y);
    buf_putc(&t->cur_agents, ']');
    t->cur_agent_count++;
}

void ba_trace_frame_scalar(ba_trace *t, const char *name, double v) {
    if (t->cur_scalar_count) buf_putc(&t->cur_scalars, ',');
    buf_json_str(&t->cur_scalars, name);
    buf_putc(&t->cur_scalars, ':');
    buf_num(&t->cur_scalars, v);
    t->cur_scalar_count++;
}

void ba_trace_end_frame(ba_trace *t) {
    if (!t->in_frame) return;
    if (t->frame_count) buf_putc(&t->frames, ',');
    buf_puts(&t->frames, "{\"t\":");
    buf_num(&t->frames, t->cur_t);
    if (t->cur_cell_count) {
        buf_puts(&t->frames, ",\"cells\":[");
        buf_puts(&t->frames, t->cur_cells.data ? t->cur_cells.data : "");
        buf_putc(&t->frames, ']');
    }
    if (t->cur_agent_count) {
        buf_puts(&t->frames, ",\"agents\":[");
        buf_puts(&t->frames, t->cur_agents.data ? t->cur_agents.data : "");
        buf_putc(&t->frames, ']');
    }
    if (t->cur_scalar_count) {
        buf_puts(&t->frames, ",\"scalars\":{");
        buf_puts(&t->frames, t->cur_scalars.data ? t->cur_scalars.data : "");
        buf_putc(&t->frames, '}');
    }
    buf_putc(&t->frames, '}');
    t->frame_count++;
    t->in_frame = 0;
}

static series *series_find(ba_trace *t, const char *name) {
    for (int i = 0; i < t->ser_n; ++i)
        if (strcmp(t->ser[i].name, name) == 0) return &t->ser[i];
    if (t->ser_n == t->ser_cap) {
        t->ser_cap = t->ser_cap ? t->ser_cap * 2 : 8;
        t->ser = (series *)realloc(t->ser, t->ser_cap * sizeof(*t->ser));
        if (!t->ser) abort();
    }
    series *s = &t->ser[t->ser_n++];
    memset(s, 0, sizeof(*s));
    s->name = strdup(name);
    return s;
}

void ba_trace_series_push(ba_trace *t, const char *name, double v) {
    series *s = series_find(t, name);
    if (s->count) buf_putc(&s->arr, ',');
    buf_num(&s->arr, v);
    s->count++;
}

void ba_trace_event(ba_trace *t, int tt, const char *kind, double price) {
    if (t->event_count) buf_putc(&t->events, ',');
    buf_puts(&t->events, "{\"t\":");
    buf_num(&t->events, tt);
    buf_puts(&t->events, ",\"kind\":");
    buf_json_str(&t->events, kind);
    buf_puts(&t->events, ",\"price\":");
    buf_num(&t->events, price);
    buf_putc(&t->events, '}');
    t->event_count++;
}

int ba_trace_write(ba_trace *t, const char *path) {
    buf out = {0};
    buf_puts(&out, "{\n  \"schema\": \"baseagent-trace/v1\",\n  \"model\": ");
    buf_json_str(&out, t->model);
    if (t->has_seed) { buf_puts(&out, ",\n  \"seed\": "); buf_num(&out, (double)t->seed); }
    if (t->has_grid) {
        buf_puts(&out, ",\n  \"grid\": {\"width\": ");
        buf_num(&out, t->gw); buf_puts(&out, ", \"height\": "); buf_num(&out, t->gh);
        buf_putc(&out, '}');
    }
    if (t->cell_kind) { buf_puts(&out, ",\n  \"cell_kind\": "); buf_json_str(&out, t->cell_kind); }
    if (t->legend_count) {
        buf_puts(&out, ",\n  \"legend\": {");
        buf_puts(&out, t->legend.data);
        buf_putc(&out, '}');
    }
    buf_puts(&out, ",\n  \"frames\": [");
    if (t->frame_count) buf_puts(&out, t->frames.data);
    buf_putc(&out, ']');
    if (t->ser_n) {
        buf_puts(&out, ",\n  \"series\": {");
        for (int i = 0; i < t->ser_n; ++i) {
            if (i) buf_putc(&out, ',');
            buf_puts(&out, "\n    ");
            buf_json_str(&out, t->ser[i].name);
            buf_puts(&out, ": [");
            if (t->ser[i].count) buf_puts(&out, t->ser[i].arr.data);
            buf_putc(&out, ']');
        }
        buf_puts(&out, "\n  }");
    }
    if (t->event_count) {
        buf_puts(&out, ",\n  \"events\": [");
        buf_puts(&out, t->events.data);
        buf_putc(&out, ']');
    }
    buf_puts(&out, "\n}\n");

    FILE *f = fopen(path, "wb");
    if (!f) { free(out.data); return 1; }
    size_t w = fwrite(out.data, 1, out.len, f);
    int rc = (w == out.len) ? 0 : 2;
    if (fclose(f) != 0) rc = 3;
    free(out.data);
    return rc;
}

void ba_trace_free(ba_trace *t) {
    if (!t) return;
    free(t->model); free(t->cell_kind);
    free(t->legend.data); free(t->frames.data);
    free(t->cur_cells.data); free(t->cur_agents.data); free(t->cur_scalars.data);
    free(t->events.data);
    for (int i = 0; i < t->ser_n; ++i) { free(t->ser[i].name); free(t->ser[i].arr.data); }
    free(t->ser);
    free(t);
}
