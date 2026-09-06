// baseagent/trace.hpp — a hand-rolled, dependency-free emitter for `baseagent-trace/v1`.
//
// Every language port emits its model run as one JSON document conforming to viz/trace-schema.md;
// the D3 template renders *any* conforming trace, so the trace is the language-neutral DATA spine
// (exactly as WIT is the language-neutral INTERFACE spine, doc 08 §2). This builder writes that JSON
// with std-only string formatting — no JSON library, no external deps — so the C++ port stays
// std-only and self-contained.
//
// Shape produced (see viz/trace-schema.md):
//   { "schema":"baseagent-trace/v1", "model":..., "seed":?, "grid":?, "legend":?, "cell_kind":?,
//     "frames":[{ "t":k, "cells":[[x,y,v],...], "agents":[[x,y],...], "scalars":{...} }],
//     "series":{...}, "events":[...] }
//   ("agents" is emitted only when a frame has agent markers, e.g. sugarscape.)
#ifndef BASEAGENT_TRACE_HPP
#define BASEAGENT_TRACE_HPP

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

namespace baseagent {

/// Format a double as compact JSON: an exact integer prints without a decimal point, otherwise up to
/// 6 significant fractional digits with trailing zeros trimmed.
inline std::string json_num(double v) {
  if (std::isnan(v)) return "null";
  if (std::isinf(v)) return "null";
  if (v == std::floor(v) && std::abs(v) < 1e15) {
    std::ostringstream os;
    os << static_cast<long long>(v);
    return os.str();
  }
  std::ostringstream os;
  os.precision(6);
  os << std::fixed << v;
  std::string s = os.str();
  std::size_t last = s.find_last_not_of('0');
  if (last != std::string::npos && s[last] == '.') --last;
  return s.substr(0, last + 1);
}

/// Escape a string for JSON.
inline std::string json_str(const std::string& s) {
  std::string out = "\"";
  for (char c : s) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (static_cast<unsigned char>(c) < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out += c;
        }
    }
  }
  out += "\"";
  return out;
}

/// A single drawable cell: [x, y, value]. `value` keys into a legend (categorical) or is ramped
/// (scalar).
struct TraceCell {
  int x;
  int y;
  double value;
};

/// A recorded tick.
struct TraceFrame {
  long t = 0;
  std::vector<TraceCell> cells;                          // optional (spatial models)
  std::vector<std::pair<std::string, double>> scalars;   // optional per-tick metrics
  std::vector<std::pair<int, int>> agents;               // optional (spatial): [x,y] agent markers
};

/// A point event (e.g. a ZI trade).
struct TraceEvent {
  long t = 0;
  std::string kind;
  std::vector<std::pair<std::string, double>> fields;    // e.g. {"price", 104}
};

/// A legend entry mapping a categorical cell value -> {label, color}.
struct LegendEntry {
  int value;
  std::string label;
  std::string color;
};

/// The trace builder. Set the header fields, add frames / series / events, then `write(path)`.
class Trace {
 public:
  explicit Trace(std::string model) : model_(std::move(model)) {}

  Trace& set_seed(std::int64_t seed) { has_seed_ = true; seed_ = seed; return *this; }
  Trace& set_grid(int w, int h) { has_grid_ = true; grid_w_ = w; grid_h_ = h; return *this; }
  Trace& set_cell_kind(const std::string& k) { cell_kind_ = k; return *this; }
  Trace& add_legend(int value, const std::string& label, const std::string& color) {
    legend_.push_back({value, label, color});
    return *this;
  }
  Trace& add_frame(TraceFrame f) { frames_.push_back(std::move(f)); return *this; }
  Trace& add_series_point(const std::string& name, double v) { series_[name].push_back(v); return *this; }
  Trace& set_series(const std::string& name, std::vector<double> v) { series_[name] = std::move(v); return *this; }
  Trace& add_event(TraceEvent e) { events_.push_back(std::move(e)); return *this; }

  std::string to_json() const {
    std::ostringstream os;
    os << "{\n";
    os << "  \"schema\": \"baseagent-trace/v1\",\n";
    os << "  \"model\": " << json_str(model_);
    if (has_seed_) os << ",\n  \"seed\": " << seed_;
    if (has_grid_) {
      os << ",\n  \"grid\": {\"width\": " << grid_w_ << ", \"height\": " << grid_h_ << "}";
    }
    if (!legend_.empty()) {
      os << ",\n  \"legend\": {";
      for (std::size_t i = 0; i < legend_.size(); ++i) {
        const auto& e = legend_[i];
        os << (i ? ", " : "") << json_str(std::to_string(e.value)) << ": {\"label\": "
           << json_str(e.label) << ", \"color\": " << json_str(e.color) << "}";
      }
      os << "}";
    }
    if (!cell_kind_.empty()) os << ",\n  \"cell_kind\": " << json_str(cell_kind_);

    // frames
    os << ",\n  \"frames\": [";
    for (std::size_t fi = 0; fi < frames_.size(); ++fi) {
      const TraceFrame& f = frames_[fi];
      os << (fi ? ",\n    " : "\n    ") << "{\"t\": " << f.t;
      if (!f.cells.empty()) {
        os << ", \"cells\": [";
        for (std::size_t ci = 0; ci < f.cells.size(); ++ci) {
          const TraceCell& c = f.cells[ci];
          os << (ci ? "," : "") << "[" << c.x << "," << c.y << "," << json_num(c.value) << "]";
        }
        os << "]";
      }
      if (!f.agents.empty()) {
        os << ", \"agents\": [";
        for (std::size_t ai = 0; ai < f.agents.size(); ++ai)
          os << (ai ? "," : "") << "[" << f.agents[ai].first << "," << f.agents[ai].second << "]";
        os << "]";
      }
      if (!f.scalars.empty()) {
        os << ", \"scalars\": {";
        for (std::size_t si = 0; si < f.scalars.size(); ++si) {
          os << (si ? ", " : "") << json_str(f.scalars[si].first) << ": "
             << json_num(f.scalars[si].second);
        }
        os << "}";
      }
      os << "}";
    }
    os << (frames_.empty() ? "]" : "\n  ]");

    // series
    if (!series_.empty()) {
      os << ",\n  \"series\": {";
      std::size_t k = 0;
      for (const auto& kv : series_) {
        os << (k++ ? ",\n    " : "\n    ") << json_str(kv.first) << ": [";
        for (std::size_t i = 0; i < kv.second.size(); ++i) {
          os << (i ? "," : "") << json_num(kv.second[i]);
        }
        os << "]";
      }
      os << "\n  }";
    }

    // events
    if (!events_.empty()) {
      os << ",\n  \"events\": [";
      for (std::size_t ei = 0; ei < events_.size(); ++ei) {
        const TraceEvent& e = events_[ei];
        os << (ei ? ",\n    " : "\n    ") << "{\"t\": " << e.t << ", \"kind\": " << json_str(e.kind);
        for (const auto& kv : e.fields) os << ", " << json_str(kv.first) << ": " << json_num(kv.second);
        os << "}";
      }
      os << "\n  ]";
    }

    os << "\n}\n";
    return os.str();
  }

  bool write(const std::string& path) const {
    std::ofstream f(path);
    if (!f) return false;
    f << to_json();
    return static_cast<bool>(f);
  }

 private:
  std::string model_;
  bool has_seed_ = false;
  std::int64_t seed_ = 0;
  bool has_grid_ = false;
  int grid_w_ = 0, grid_h_ = 0;
  std::string cell_kind_;
  std::vector<LegendEntry> legend_;
  std::vector<TraceFrame> frames_;
  std::map<std::string, std::vector<double>> series_;
  std::vector<TraceEvent> events_;
};

}  // namespace baseagent

#endif  // BASEAGENT_TRACE_HPP
