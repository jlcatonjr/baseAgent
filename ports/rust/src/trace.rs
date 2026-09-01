//! `baseagent-trace/v1` emitter — the language-neutral viz DATA spine (see `viz/trace-schema.md`).
//!
//! Every port emits its run as one JSON document conforming to `baseagent-trace/v1`; the shared D3
//! template (`viz/index.html`) renders *any* conforming trace with no knowledge of the producing
//! language. This module hand-rolls the JSON writer — **no `serde`** — precisely so the crate builds
//! fully offline with zero dependencies (Cargo.toml `[dependencies]` is empty). The writer emits a
//! deterministic, minimal, spec-valid document.
//!
//! Schema reference (from `viz/trace-schema.md`):
//! - `schema` (exact `"baseagent-trace/v1"`) and `model` are REQUIRED; everything else is optional.
//! - `grid`/`frames[].cells` appear for SPATIAL models; `series`/`events` for time-series models.
//! - `cells` are `[x, y, value]`; `value` keys into `legend` (categorical) or is a scalar the D3
//!   ramps. `series` arrays align to `frames` order. `events` are optional point records.

use std::fmt::Write as _;

/// One recorded tick.
pub struct Frame {
    pub t: u64,
    /// Cells worth drawing: `(x, y, value)`. Empty for non-spatial models.
    pub cells: Vec<(i64, i64, f64)>,
    /// Agent positions `(x, y)` drawn as MARKERS on top of `cells` (Sugarscape's cells are the sugar
    /// heatmap, so agents need their own layer to be visible). Empty when not used.
    pub agents: Vec<(i64, i64)>,
    /// Per-tick named metrics.
    pub scalars: Vec<(String, f64)>,
}

impl Frame {
    pub fn new(t: u64) -> Self {
        Frame { t, cells: Vec::new(), agents: Vec::new(), scalars: Vec::new() }
    }
    pub fn scalar(mut self, name: &str, v: f64) -> Self {
        self.scalars.push((name.to_string(), v));
        self
    }
}

/// One point event (e.g. a ZI trade at a price).
pub struct Event {
    pub t: u64,
    pub kind: String,
    pub price: f64,
}

/// A `baseagent-trace/v1` document builder.
pub struct Trace {
    pub model: String,
    pub seed: Option<u64>,
    pub grid: Option<(i64, i64)>,
    /// `(value_key, label, color)` triples for a categorical legend.
    pub legend: Vec<(String, String, String)>,
    pub cell_kind: Option<String>,
    pub frames: Vec<Frame>,
    pub series: Vec<(String, Vec<f64>)>,
    pub events: Vec<Event>,
}

impl Trace {
    pub fn new(model: &str) -> Self {
        Trace {
            model: model.to_string(),
            seed: None,
            grid: None,
            legend: Vec::new(),
            cell_kind: None,
            frames: Vec::new(),
            series: Vec::new(),
            events: Vec::new(),
        }
    }

    pub fn seed(mut self, s: u64) -> Self {
        self.seed = Some(s);
        self
    }
    pub fn grid(mut self, w: i64, h: i64) -> Self {
        self.grid = Some((w, h));
        self
    }
    pub fn cell_kind(mut self, kind: &str) -> Self {
        self.cell_kind = Some(kind.to_string());
        self
    }
    pub fn legend_entry(mut self, value: &str, label: &str, color: &str) -> Self {
        self.legend.push((value.to_string(), label.to_string(), color.to_string()));
        self
    }
    pub fn series(&mut self, name: &str, values: Vec<f64>) {
        self.series.push((name.to_string(), values));
    }

    /// Serialize to a `baseagent-trace/v1` JSON string.
    pub fn to_json(&self) -> String {
        let mut s = String::new();
        s.push('{');
        write_kv_str(&mut s, "schema", "baseagent-trace/v1", true);
        s.push(',');
        write_kv_str(&mut s, "model", &self.model, false);

        if let Some(seed) = self.seed {
            s.push(',');
            let _ = write!(s, "\"seed\":{seed}");
        }

        if let Some((w, h)) = self.grid {
            s.push(',');
            let _ = write!(s, "\"grid\":{{\"width\":{w},\"height\":{h}}}");
        }

        if !self.legend.is_empty() {
            s.push_str(",\"legend\":{");
            for (i, (val, label, color)) in self.legend.iter().enumerate() {
                if i > 0 {
                    s.push(',');
                }
                s.push('"');
                push_escaped(&mut s, val);
                s.push_str("\":{");
                write_kv_str(&mut s, "label", label, true);
                s.push(',');
                write_kv_str(&mut s, "color", color, false);
                s.push('}');
            }
            s.push('}');
        }

        if let Some(kind) = &self.cell_kind {
            s.push(',');
            write_kv_str(&mut s, "cell_kind", kind, false);
        }

        // frames (required)
        s.push_str(",\"frames\":[");
        for (fi, frame) in self.frames.iter().enumerate() {
            if fi > 0 {
                s.push(',');
            }
            s.push('{');
            let _ = write!(s, "\"t\":{}", frame.t);
            if !frame.cells.is_empty() {
                s.push_str(",\"cells\":[");
                for (ci, (x, y, v)) in frame.cells.iter().enumerate() {
                    if ci > 0 {
                        s.push(',');
                    }
                    s.push('[');
                    let _ = write!(s, "{x},{y},");
                    push_number(&mut s, *v);
                    s.push(']');
                }
                s.push(']');
            }
            if !frame.agents.is_empty() {
                s.push_str(",\"agents\":[");
                for (ai, (x, y)) in frame.agents.iter().enumerate() {
                    if ai > 0 {
                        s.push(',');
                    }
                    let _ = write!(s, "[{x},{y}]");
                }
                s.push(']');
            }
            if !frame.scalars.is_empty() {
                s.push_str(",\"scalars\":{");
                for (si, (name, v)) in frame.scalars.iter().enumerate() {
                    if si > 0 {
                        s.push(',');
                    }
                    s.push('"');
                    push_escaped(&mut s, name);
                    s.push_str("\":");
                    push_number(&mut s, *v);
                }
                s.push('}');
            }
            s.push('}');
        }
        s.push(']');

        if !self.series.is_empty() {
            s.push_str(",\"series\":{");
            for (si, (name, vals)) in self.series.iter().enumerate() {
                if si > 0 {
                    s.push(',');
                }
                s.push('"');
                push_escaped(&mut s, name);
                s.push_str("\":[");
                for (vi, v) in vals.iter().enumerate() {
                    if vi > 0 {
                        s.push(',');
                    }
                    push_number(&mut s, *v);
                }
                s.push(']');
            }
            s.push('}');
        }

        if !self.events.is_empty() {
            s.push_str(",\"events\":[");
            for (ei, ev) in self.events.iter().enumerate() {
                if ei > 0 {
                    s.push(',');
                }
                s.push('{');
                let _ = write!(s, "\"t\":{},", ev.t);
                write_kv_str(&mut s, "kind", &ev.kind, false);
                s.push_str(",\"price\":");
                push_number(&mut s, ev.price);
                s.push('}');
            }
            s.push(']');
        }

        s.push('}');
        s
    }
}

/// Write `"key":"value"` (value JSON-escaped). `first` controls nothing here; kept for call-site
/// symmetry with a leading-comma convention handled by callers.
fn write_kv_str(s: &mut String, key: &str, value: &str, _first: bool) {
    s.push('"');
    push_escaped(s, key);
    s.push_str("\":\"");
    push_escaped(s, value);
    s.push('"');
}

/// Append a JSON-escaped string body (no surrounding quotes).
fn push_escaped(s: &mut String, raw: &str) {
    for ch in raw.chars() {
        match ch {
            '"' => s.push_str("\\\""),
            '\\' => s.push_str("\\\\"),
            '\n' => s.push_str("\\n"),
            '\r' => s.push_str("\\r"),
            '\t' => s.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                let _ = write!(s, "\\u{:04x}", c as u32);
            }
            c => s.push(c),
        }
    }
}

/// Append a finite number; integral values print without a decimal point, non-finite as `null`.
fn push_number(s: &mut String, v: f64) {
    if !v.is_finite() {
        s.push_str("null");
    } else if v.fract() == 0.0 && v.abs() < 9.007_199_254_740_992e15 {
        let _ = write!(s, "{}", v as i64);
    } else {
        // A compact, round-trippable decimal. Rust's default f64 Display is shortest round-trip.
        let _ = write!(s, "{v}");
    }
}
