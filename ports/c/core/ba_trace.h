/* ba_trace.h — a `baseagent-trace/v1` JSON emitter for the C anchor (viz/trace-schema.md).
 *
 * Every language port emits its run as ONE JSON document conforming to the trace schema, so the same
 * D3 template (viz/index.html) renders a C, Python, or JS model unchanged. This is the C emitter:
 * a small growable-buffer JSON writer with no external deps. It emits exactly the schema's shape —
 * `schema`, `model`, optional `seed`/`grid`/`legend`/`cell_kind`, `frames[]`, `series{}`, `events[]`.
 */
#ifndef BA_TRACE_H
#define BA_TRACE_H

#include <stdbool.h>

typedef struct ba_trace ba_trace;

/* Create a trace for `model` (free-text model name — the schema's required `model` field). */
ba_trace *ba_trace_new(const char *model);

void ba_trace_set_seed(ba_trace *t, long seed);
void ba_trace_set_grid(ba_trace *t, int width, int height);
/* "categorical" (values key into legend) or "scalar" (D3 ramps the number). */
void ba_trace_set_cell_kind(ba_trace *t, const char *kind);
/* Map a cell value -> {label, color} (categorical models). `color` is a CSS hex like "#1f77b4". */
void ba_trace_add_legend(ba_trace *t, int value, const char *label, const char *color);

/* Frames: begin a frame at tick `tt`, push its cells / scalars, then end it. */
void ba_trace_begin_frame(ba_trace *t, int tt);
void ba_trace_frame_cell(ba_trace *t, int x, int y, double value);   /* [x,y,value] */
void ba_trace_frame_agent(ba_trace *t, int x, int y);                /* [x,y] agent marker */
void ba_trace_frame_scalar(ba_trace *t, const char *name, double v); /* frames[].scalars */
void ba_trace_end_frame(ba_trace *t);

/* Named time-series (arrays aligned to frame order, or standalone). */
void ba_trace_series_push(ba_trace *t, const char *name, double v);

/* Point events (ZI trades: {t, kind, price}). */
void ba_trace_event(ba_trace *t, int tt, const char *kind, double price);

/* Serialize to `path`. Returns 0 on success, non-zero on I/O error. */
int  ba_trace_write(ba_trace *t, const char *path);
void ba_trace_free(ba_trace *t);

#endif /* BA_TRACE_H */
