// cda_v15.hpp -- Experiment 1's v15 continuous double auction, natively in C++17 (integration plan item T4-4).
//
// Normative text: docs/specs/cda-v15.spec.md (v15). Reference: baseagent.markets.cda.v15.run, i.e.
// CDAMarketModel(institution="kevin_cda") with its recorder (_period_kevin / _observed_step), strategies.py and
// market.py. Every draw follows docs/specs/rng-cpython-mt19937.spec.md (mt19937.hpp). Arithmetic is IEEE-754
// binary64 in the order the reference writes it; build with -ffp-contract=off and without fast-math.
//
// Structure. The model (`Run`) is the authority root: it owns the book, the quote/trade mirrors, the traders'
// private state (valuation, menu, generator) and the event recorder. Strategies see only what the reference's
// capabilities expose to them: the trader's own valuation, menu, legal range, generator and fill status, the best
// bid/ask prices, and the public shout feed (ZIP, GD). The recorder is model-side observation, as in the reference.
#pragma once

#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

#include "hashes.hpp"
#include "mt19937.hpp"
#include "pyrepr.hpp"

namespace v15 {

// ------------------------------------------------------------------------------------------------ parameters (§2)
constexpr int PERIODS = 5, TURNS = 20, QUIESCENCE = 8, GRID_LOW = 10, INITIAL_WEALTH = 100;
constexpr int C_MIN = 10, V_MAX = 110;

struct World { const char* name; int values[15]; int costs[15]; };
inline const World* find_world(const std::string& w) {
    static const World W[3] = {
        {"symmetric", {110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12},
                      {10, 17, 24, 31, 38, 45, 52, 59, 66, 73, 80, 87, 94, 101, 108}},
        {"steep", {110, 95, 80, 65, 50, 47, 44, 41, 38, 35, 32, 29, 26, 23, 20},
                  {10, 25, 40, 55, 70, 73, 76, 79, 82, 85, 88, 91, 94, 97, 100}},
        {"lopsided", {110, 103, 96, 89, 82, 75, 68, 61, 54, 47, 40, 33, 26, 19, 12},
                     {10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38}},
    };
    for (const World& x : W) if (w == x.name) return &x;
    return nullptr;
}

struct ZipParams { double beta_lo, beta_hi, gamma_lo, gamma_hi, m_lo, m_hi, cr, ca; };
constexpr ZipParams ZIP_PUBLISHED{0.1, 0.5, 0.0, 0.1, 0.05, 0.35, 0.05, 0.05};
constexpr ZipParams ZIP_TUNED{0.09931934366455454, 0.15430917194595967, 0.09410636327257658, 0.1420406940239633,
                              0.025620849224528078, 0.11793171767758118, 0.03461330719729248, 4.2764120994758725};

enum class Policy { ZI, TAKE, ZIP, GD };
struct Arm {
    std::string label;
    Policy policy;
    bool unconstrained;
    ZipParams zp{};
    bool posted = false;          // ZIP learning: "posted" (ZIP-posted) or "latent"
};
inline bool find_arm(const std::string& label, Arm& out) {
    if (label == "ZI-C") out = {label, Policy::ZI, false};
    else if (label == "ZI-U") out = {label, Policy::ZI, true};
    else if (label == "TAKE") out = {label, Policy::TAKE, false};
    else if (label == "ZIP") out = {label, Policy::ZIP, false, ZIP_PUBLISHED, false};
    else if (label == "ZIP-posted") out = {label, Policy::ZIP, false, ZIP_PUBLISHED, true};
    else if (label == "ZIP-tuned") out = {label, Policy::ZIP, false, ZIP_TUNED, false};
    else if (label == "GD") out = {label, Policy::GD, false};
    else return false;
    return true;
}

// Python's math.floor / math.ceil of a true division of integers (step > 0).
inline int64_t floor_div(int64_t a, int64_t b) { int64_t q = a / b; if ((a % b != 0) && ((a < 0) != (b < 0))) --q; return q; }
inline int64_t ceil_div(int64_t a, int64_t b) { return -floor_div(-a, b); }

// Grid points low + k*step inside [lo, hi], ascending (§3).
inline std::vector<int> grid_menu(int lo, int hi, int low, int step) {
    std::vector<int> m;
    for (int64_t k = ceil_div(lo - low, step); k <= floor_div(hi - low, step); ++k) m.push_back(int(low + k * step));
    return m;
}

// ------------------------------------------------------------------------------------------------ the run
struct Result { std::string canonical_sha, recorded_sha; int n_events; };

class Run {
public:
    static constexpr int NONE = -1;

    Run(const World& w, const Arm& arm, int Q /* NONE = no cap */, int64_t seed, int grid_step)
        : w_(w), arm_(arm), Q_(Q), seed_(seed), step_(grid_step), model_rng_(PyRandom::from_int(seed)) {
        if (grid_step <= 0) throw std::invalid_argument("grid_step must be positive");
        traders_.reserve(30);
        for (int aid = 0; aid < 30; ++aid) {
            bool buyer = aid < 15;
            int val = buyer ? w.values[aid] : w.costs[aid - 15];
            std::string key = std::to_string(seed);
            key += '\0';
            key += std::to_string(aid);                       // f"{seed}\x00{aid!r}" for an integer key
            traders_.push_back(Trader{aid, buyer, val, 0, 0, {}, true, 0, 0.0, 0.0, 0.0, 0.0,
                                      PyRandom::from_string(key)});
            Trader& t = traders_.back();
            if (arm.unconstrained) { t.lo = C_MIN; t.hi = V_MAX; }
            else if (buyer) { t.lo = C_MIN; t.hi = val; }
            else { t.lo = val; t.hi = V_MAX; }
            t.menu = grid_menu(t.lo, t.hi, GRID_LOW, step_);
            if (t.menu.empty()) throw std::runtime_error("empty price menu");
        }
        // ZIP initial state, in id order, from each trader's own substream: margin, beta, gamma (§3).
        if (arm.policy == Policy::ZIP) {
            const ZipParams& z = arm.zp;
            for (Trader& t : traders_) {
                double mg = z.m_lo + (z.m_hi - z.m_lo) * t.rng.random();
                t.beta = z.beta_lo + (z.beta_hi - z.beta_lo) * t.rng.random();
                t.gamma = z.gamma_lo + (z.gamma_hi - z.gamma_lo) * t.rng.random();
                t.prev = 0.0;
                t.margin = t.buyer ? -mg : mg;
            }
        }
        for (int i = 0; i < 30; ++i) wealth_[i] = INITIAL_WEALTH;
    }

    // Runs all periods; returns the hashes and the event count. If `lines` is given, every event's canonical text
    // (start.code null) is appended to it, one per element (for debugging against the reference).
    Result run(const std::string& code_text, std::vector<std::string>* lines = nullptr) {
        lines_ = lines;
        std::string pre, post;
        start_parts(pre, post);
        if (lines_) lines_->push_back(pre + "null" + post);
        for (int p = 0; p < PERIODS; ++p) period(p);
        {
            begin();
            out_ += "{\"e\":"; out_ += std::to_string(ne_); out_ += ",\"k\":\"end\",\"wealth\":[";
            for (int i = 0; i < 30; ++i) { if (i) out_ += ','; out_ += std::to_string(wealth_[i]); }
            out_ += "]}";
            finish();
        }
        Sha256 c, r;
        c.update("[", 1); c.update(pre); c.update("null", 4); c.update(post); c.update(tail_); c.update("]", 1);
        r.update("[", 1); r.update(pre); r.update(code_text); r.update(post); r.update(tail_); r.update("]", 1);
        return Result{c.hex(), r.hex(), ne_};
    }

private:
    struct Trader {
        int aid;
        bool buyer;
        int val;
        int lo, hi;                // legal range (no-loss, or the whole band when unconstrained)
        std::vector<int> menu;
        bool active;
        int surplus;
        double margin, beta, gamma, prev;   // ZIP state
        PyRandom rng;              // the trader's substream
    };
    struct Msg { char side; int price; char status; int episode; };   // GD message; status 'p', 'a' or 'r'

    // ---------------------------------------------------------------- event text (keys sorted by code point)
    void begin() { if (lines_) mark_ = out_.size(); }
    void finish() {
        if (lines_) lines_->push_back(out_.substr(mark_));
        tail_ += ',';
        tail_ += out_;
        out_.clear();
        ++ne_;
    }
    void num_or_null(int v) { if (v == NONE) out_ += "null"; else out_ += std::to_string(v); }
    void book_text(const int bk[4]) {
        out_ += '[';
        for (int i = 0; i < 4; ++i) { if (i) out_ += ','; num_or_null(bk[i]); }
        out_ += ']';
    }
    void start_parts(std::string& pre, std::string& post) {
        pre = "{\"Q\":";
        pre += Q_ == NONE ? std::string("null") : std::to_string(Q_);
        pre += ",\"arm\":{\"label\":\"" + arm_.label + "\",\"policy\":\"";
        pre += arm_.policy == Policy::ZI ? "zi" : arm_.policy == Policy::TAKE ? "take" : arm_.policy == Policy::ZIP ? "zip" : "gd";
        pre += "\",\"unconstrained\":";
        pre += arm_.unconstrained ? "true" : "false";
        if (arm_.policy == Policy::ZIP) {
            const ZipParams& z = arm_.zp;
            pre += ",\"zip_learning\":\"";
            pre += arm_.posted ? "posted" : "latent";
            pre += "\",\"zip_params\":{\"beta_hi\":"; append_py_repr(pre, z.beta_hi);
            pre += ",\"beta_lo\":"; append_py_repr(pre, z.beta_lo);
            pre += ",\"ca\":"; append_py_repr(pre, z.ca);
            pre += ",\"cr\":"; append_py_repr(pre, z.cr);
            pre += ",\"gamma_hi\":"; append_py_repr(pre, z.gamma_hi);
            pre += ",\"gamma_lo\":"; append_py_repr(pre, z.gamma_lo);
            pre += ",\"m_hi\":"; append_py_repr(pre, z.m_hi);
            pre += ",\"m_lo\":"; append_py_repr(pre, z.m_lo);
            pre += '}';
        }
        pre += "},\"code\":";
        post = ",\"descending\":false,\"e\":0,\"grid_step\":" + std::to_string(step_) +
               ",\"k\":\"start\",\"periods\":" + std::to_string(PERIODS) + ",\"seed\":" + std::to_string(seed_) +
               ",\"world\":\"" + w_.name + "\"}";
        ne_ = 1;
    }

    // ---------------------------------------------------------------- the book (§4) and its quote mirror
    void native_book(int bk[4]) const { bk[0] = bid_p_; bk[1] = bid_o_; bk[2] = ask_p_; bk[3] = ask_o_; }
    bool has_fill(const Trader& t) const { return fill_[t.aid] != NONE; }
    void settle(Trader& t, int price) {
        t.surplus = t.buyer ? t.val - price : price - t.val;
        t.active = false;
    }

    // ---------------------------------------------------------------- strategies (§6)
    int zi_quote(Trader& t) { return t.menu[size_t(t.rng.randbelow(t.menu.size()))]; }   // randint(0, len-1)

    double zip_latent(const Trader& t) const { return double(t.val) * (1.0 + t.margin); }
    int zip_posted(const Trader& t) const {
        double p = zip_latent(t);
        // Python: min(max(latent, lo), hi); only the value matters below.
        if (p < double(t.lo)) p = double(t.lo);
        if (p > double(t.hi)) p = double(t.hi);
        int best = t.menu[0];
        double bd = std::fabs(double(best) - p);
        for (size_t i = 1; i < t.menu.size(); ++i) {     // ascending: a strict improvement keeps ties at the lower
            double d = std::fabs(double(t.menu[i]) - p);
            if (d < bd) { bd = d; best = t.menu[i]; }
        }
        return best;
    }
    double zip_price(const Trader& t) const { return arm_.posted ? double(zip_posted(t)) : zip_latent(t); }
    void zip_alter(Trader& t, double target) {
        double p = zip_price(t);
        double change = (1.0 - t.gamma) * t.beta * (target - p) + t.gamma * t.prev;
        t.prev = change;
        double nw = (p + change) / double(t.val) - 1.0;
        if (t.buyer) { if (-1.0 <= nw && nw < 0.0) t.margin = nw; }
        else if (nw > 0.0) t.margin = nw;
    }
    double zip_up(Trader& t, double x) {
        double r1 = t.rng.random();
        double a = x * (1.0 + arm_.zp.cr * r1);
        double r2 = t.rng.random();
        return a + arm_.zp.ca * r2;
    }
    double zip_down(Trader& t, double x) {
        double r1 = t.rng.random();
        double a = x * (1.0 - arm_.zp.cr * r1);
        double r2 = t.rng.random();
        return a - arm_.zp.ca * r2;
    }
    // One trader's share of the feed: accepted (a trade at q; `side` the side of the quote hit) or a quote that
    // stood (`side` its side, q its price). §6.3 table.
    void zip_react(Trader& t, bool accepted, char side, double q) {
        double p = zip_price(t);
        bool avail = t.active && !has_fill(t);
        if (!t.buyer) {
            if (accepted) {
                if (p <= q) zip_alter(t, zip_up(t, q));
                else if (side == 'b' && avail && p >= q) zip_alter(t, zip_down(t, q));
            } else if (side == 'a' && avail && p >= q) zip_alter(t, zip_down(t, q));
        } else {
            if (accepted) {
                if (p >= q) zip_alter(t, zip_down(t, q));
                else if (side == 'a' && avail && p <= q) zip_alter(t, zip_up(t, q));
            } else if (side == 'b' && avail && p <= q) zip_alter(t, zip_up(t, q));
        }
    }
    void zip_feed(bool accepted, char side, double q) {
        if (arm_.policy != Policy::ZIP) return;
        for (Trader& t : traders_) zip_react(t, accepted, side, q);   // subscription order = id order
    }

    // GD: one shared public message history (every GD trader builds the same one from the same public events).
    void gd_window(std::vector<const Msg*>& W) const {
        W.clear();
        int lo_ep = gd_trades_ - 5;
        for (const Msg& m : msgs_) if (m.episode >= lo_ep && m.status != 'p') W.push_back(&m);
    }
    static double gd_belief(bool buyer, int x, const std::vector<const Msg*>& W) {
        int num = 0, den = 0;
        if (!buyer) {
            for (const Msg* r : W) if ((r->side == 'a' && r->status == 'a' && r->price >= x) || (r->side == 'b' && r->price >= x)) ++num;
            den = num;
            for (const Msg* r : W) if (r->side == 'a' && r->status == 'r' && r->price <= x) ++den;
        } else {
            for (const Msg* r : W) if ((r->side == 'b' && r->status == 'a' && r->price <= x) || (r->side == 'a' && r->price <= x)) ++num;
            den = num;
            for (const Msg* r : W) if (r->side == 'b' && r->status == 'r' && r->price >= x) ++den;
        }
        return den ? double(num) / double(den) : 0.0;
    }
    int gd_quote(Trader& t, const std::vector<const Msg*>& W) {
        struct Ev { int x; bool has; double v; bool cross; };
        std::vector<Ev> evs;
        evs.reserve(t.menu.size());
        int v = t.val;
        bool bb = bid_p_ != NONE, ba = ask_p_ != NONE;
        for (int x : t.menu) {
            if (t.buyer) {
                if (ba && x >= ask_p_) evs.push_back({x, true, double(v - ask_p_), true});
                else if (bb && x <= bid_p_) evs.push_back({x, true, 0.0, false});
                else if (!W.empty()) evs.push_back({x, true, double(v - x) * gd_belief(true, x, W), false});
                else evs.push_back({x, false, 0.0, false});
            } else {
                if (bb && x <= bid_p_) evs.push_back({x, true, double(bid_p_ - v), true});
                else if (ba && x >= ask_p_) evs.push_back({x, true, 0.0, false});
                else if (!W.empty()) evs.push_back({x, true, double(x - v) * gd_belief(false, x, W), false});
                else evs.push_back({x, false, 0.0, false});
            }
        }
        if (W.empty()) {
            std::vector<Ev> crosses;
            for (const Ev& e : evs) if (e.cross && e.v > 0) crosses.push_back(e);
            if (crosses.empty()) return zi_quote(t);
            evs.swap(crosses);
        }
        bool have = false;
        int bx = 0;
        double bv = 0.0;
        auto consider = [&](const Ev& e) {
            if (!e.has) return;
            if (!have || e.v > bv + 1e-12) { have = true; bx = e.x; bv = e.v; }
        };
        if (t.buyer) for (size_t i = evs.size(); i-- > 0;) consider(evs[i]);   // descending price for a buyer
        else for (const Ev& e : evs) consider(e);
        if (!have) throw std::logic_error("GD: no valued price");
        return bx;
    }

    // ---------------------------------------------------------------- one period (§5)
    void period(int p) {
        begin();
        out_ += "{\"e\":"; out_ += std::to_string(ne_); out_ += ",\"k\":\"pstart\",\"p\":"; out_ += std::to_string(p); out_ += '}';
        finish();
        // reset: empty book (the mirror is already empty after the previous period's expiry), no fills, no trades
        bid_p_ = bid_o_ = ask_p_ = ask_o_ = NONE;
        bid_q_ = ask_q_ = NONE;
        for (int i = 0; i < 30; ++i) fill_[i] = NONE;
        ntx_ = 0;
        for (Trader& t : traders_) { t.active = true; t.surplus = 0; }

        int stale = 0, ticks = 0;
        const char* stop = "turn_limit";
        std::vector<int> order(30);
        for (int t = 0; t < TURNS; ++t) {
            int before = ntx_;
            for (int i = 0; i < 30; ++i) order[i] = i;
            model_rng_.shuffle(order);
            begin();
            out_ += "{\"e\":"; out_ += std::to_string(ne_); out_ += ",\"k\":\"turn\",\"order\":[";
            for (int i = 0; i < 30; ++i) { if (i) out_ += ','; out_ += std::to_string(order[i]); }
            out_ += "],\"p\":"; out_ += std::to_string(p); out_ += ",\"t\":"; out_ += std::to_string(t); out_ += '}';
            finish();
            bool hit_cap = false;
            for (int s = 0; s < 30; ++s) {
                observed_step(traders_[size_t(order[s])], p, t, s);
                if (Q_ != NONE && ntx_ >= Q_) { hit_cap = true; break; }
            }
            ++ticks;
            if (hit_cap) { stop = "capacity"; break; }
            if (ntx_ == before) {
                ++stale;
                if (stale >= QUIESCENCE && bid_p_ == NONE && ask_p_ == NONE) { stop = "quiet"; break; }
            } else {
                stale = 0;
            }
        }
        // end of period: expiry (bid then ask), then the settlement of outstanding fills in id order
        int pre[4];
        native_book(pre);
        std::vector<int> expired;
        if (bid_q_ != NONE) expired.push_back(bid_q_);
        if (ask_q_ != NONE) expired.push_back(ask_q_);
        bid_q_ = ask_q_ = NONE;
        bid_p_ = bid_o_ = ask_p_ = ask_o_ = NONE;
        for (int q : expired) gd_resolve(q, 'r');
        for (Trader& a : traders_) {
            if (fill_[a.aid] != NONE && a.active) {
                settle(a, fill_[a.aid]);
                begin();
                out_ += "{\"a\":"; out_ += std::to_string(a.aid); out_ += ",\"e\":"; out_ += std::to_string(ne_);
                out_ += ",\"k\":\"book\",\"p\":"; out_ += std::to_string(p); out_ += ",\"price\":";
                out_ += std::to_string(fill_[a.aid]); out_ += ",\"s\":null,\"t\":null,\"when\":\"end\"}";
                finish();
            }
        }
        begin();
        out_ += "{\"bk\":"; book_text(pre); out_ += ",\"e\":"; out_ += std::to_string(ne_); out_ += ",\"expired\":[";
        for (size_t i = 0; i < expired.size(); ++i) { if (i) out_ += ','; out_ += std::to_string(expired[i]); }
        out_ += "],\"k\":\"pend\",\"p\":"; out_ += std::to_string(p); out_ += ",\"stop\":\""; out_ += stop;
        out_ += "\",\"ticks\":"; out_ += std::to_string(ticks); out_ += ",\"trades\":"; out_ += std::to_string(ntx_);
        out_ += '}';
        finish();
        for (Trader& a : traders_) wealth_[a.aid] += a.surplus;
    }

    void gd_resolve(int qid, char status) {
        if (arm_.policy != Policy::GD) return;
        if (qid >= 0 && size_t(qid) < msg_of_q_.size() && msg_of_q_[size_t(qid)] != NONE)
            msgs_[size_t(msg_of_q_[size_t(qid)])].status = status;
    }

    void observed_step(Trader& a, int p, int t, int s) {
        if (!a.active) return;
        if (has_fill(a)) {
            int f = fill_[a.aid];
            settle(a, f);
            begin();
            out_ += "{\"a\":"; out_ += std::to_string(a.aid); out_ += ",\"e\":"; out_ += std::to_string(ne_);
            out_ += ",\"k\":\"book\",\"p\":"; out_ += std::to_string(p); out_ += ",\"price\":"; out_ += std::to_string(f);
            out_ += ",\"s\":"; out_ += std::to_string(s); out_ += ",\"t\":"; out_ += std::to_string(t);
            out_ += ",\"when\":\"turn\"}";
            finish();
            return;
        }
        // a decision opportunity: the context, then the strategy's price, then the submission (§5, §5.1)
        ++oid_;
        int bk[4];
        native_book(bk);
        int n = ntx_;
        std::string st;
        std::vector<const Msg*> W;
        if (arm_.policy == Policy::ZIP) {
            st = "{\"margin\":"; append_py_repr(st, a.margin); st += ",\"prev\":"; append_py_repr(st, a.prev); st += '}';
        } else if (arm_.policy == Policy::GD) {
            gd_window(W);
            Sha1 h;
            for (size_t i = 0; i < W.size(); ++i) {
                std::string part;
                if (i) part += ',';
                part += W[i]->side; part += std::to_string(W[i]->price); part += W[i]->status;
                part += std::to_string(W[i]->episode);
                h.update(part);
            }
            st = "{\"fp\":\"" + h.hex().substr(0, 16) + "\",\"window\":" + std::to_string(W.size()) + '}';
        }
        int price;
        switch (arm_.policy) {
            case Policy::ZI: price = zi_quote(a); break;
            case Policy::TAKE:
                if (a.buyer && ask_p_ != NONE && ask_p_ < a.val) price = ask_p_;
                else if (!a.buyer && bid_p_ != NONE && bid_p_ > a.val) price = bid_p_;
                else price = zi_quote(a);
                break;
            case Policy::ZIP: price = zip_posted(a); break;
            default: price = gd_quote(a, W); break;
        }
        // submit
        char side = a.buyer ? 'b' : 'a';
        int same_pre = a.buyer ? bid_q_ : ask_q_;
        int qid = nq_++;
        std::string tail;    // the outcome part of the opp event, from "o" on (keys after "n")
        bool crossed = a.buyer ? (ask_p_ != NONE && price >= ask_p_) : (bid_p_ != NONE && price <= bid_p_);
        if (crossed) {
            int exec = a.buyer ? ask_p_ : bid_p_;
            int cp = a.buyer ? ask_o_ : bid_o_;
            int opp_q = a.buyer ? ask_q_ : bid_q_;
            fill_[a.aid] = exec;
            fill_[cp] = exec;
            ++ntx_;
            bid_p_ = bid_o_ = ask_p_ = ask_o_ = NONE;
            int tid = ntr_++;
            int buyer = a.buyer ? a.aid : cp, seller = a.buyer ? cp : a.aid;
            bid_q_ = ask_q_ = NONE;
            // public events: resolve(standing, accepted), resolve(cleared same side, rejected), shout(accepted)
            if (opp_q != NONE) gd_resolve(opp_q, 'a');
            if (same_pre != NONE) gd_resolve(same_pre, 'r');
            if (arm_.policy == Policy::GD) ++gd_trades_;
            zip_feed(true, a.buyer ? 'a' : 'b', double(exec));
            settle(a, exec);                           // the crossing trader books at once
            tail = "\"o\":\"trade\",\"oid\":" + std::to_string(oid_) + ",\"p\":" + std::to_string(p) +
                   ",\"q\":" + std::to_string(qid) + ",\"r\":null,\"s\":" + std::to_string(s) +
                   (st.empty() ? std::string() : ",\"st\":" + st) + ",\"t\":" + std::to_string(t) +
                   ",\"tr\":{\"booked_now\":" + std::to_string(a.aid) + ",\"buyer\":" + std::to_string(buyer) +
                   ",\"cl\":" + (same_pre == NONE ? std::string("null") : std::to_string(same_pre)) +
                   ",\"price\":" + std::to_string(exec) + ",\"seller\":" + std::to_string(seller) +
                   ",\"sq\":" + (opp_q == NONE ? std::string("null") : std::to_string(opp_q)) +
                   ",\"tid\":" + std::to_string(tid) + "},\"who\":\"rule\"}";
        } else {
            bool improves = a.buyer ? (bid_p_ == NONE || price > bid_p_) : (ask_p_ == NONE || price < ask_p_);
            std::string o;
            if (improves) {
                if (a.buyer) { bid_p_ = price; bid_o_ = a.aid; bid_q_ = qid; }
                else { ask_p_ = price; ask_o_ = a.aid; ask_q_ = qid; }
                if (same_pre != NONE) gd_resolve(same_pre, 'r');          // displaced
                if (arm_.policy == Policy::GD) {
                    if (msg_of_q_.size() <= size_t(qid)) msg_of_q_.resize(size_t(qid) + 1, NONE);
                    msg_of_q_[size_t(qid)] = int(msgs_.size());
                    msgs_.push_back(Msg{side, price, 'p', gd_trades_});
                }
                zip_feed(false, side, double(price));
            }
            tail = std::string("\"o\":\"") + (improves ? "stand" : "ignore") + "\",\"oid\":" + std::to_string(oid_) +
                   ",\"p\":" + std::to_string(p) + ",\"q\":" + std::to_string(qid) + ",\"r\":null,\"s\":" +
                   std::to_string(s) + (st.empty() ? std::string() : ",\"st\":" + st) + ",\"t\":" + std::to_string(t) +
                   ",\"who\":\"rule\"";
            if (improves) tail += std::string(",\"x\":") + (same_pre == NONE ? "null" : std::to_string(same_pre));
            tail += '}';
        }
        begin();
        out_ += "{\"a\":"; out_ += std::to_string(a.aid); out_ += ",\"bk\":"; book_text(bk);
        out_ += ",\"d\":"; out_ += std::to_string(price); out_ += ",\"e\":"; out_ += std::to_string(ne_);
        out_ += ",\"k\":\"opp\",\"n\":"; out_ += std::to_string(n); out_ += ',';
        out_ += tail;
        finish();
    }

    const World& w_;
    Arm arm_;
    int Q_;
    int64_t seed_;
    int step_;
    PyRandom model_rng_;
    std::vector<Trader> traders_;
    int wealth_[30];
    int fill_[30];
    int bid_p_ = NONE, bid_o_ = NONE, ask_p_ = NONE, ask_o_ = NONE;   // the book
    int bid_q_ = NONE, ask_q_ = NONE;                                 // the quote-id mirror
    int ntx_ = 0;      // trades this period
    int nq_ = 0;       // quote ids, run-wide
    int ntr_ = 0;      // trade ids, run-wide
    int oid_ = 0;      // decision opportunities, run-wide (from 1)
    std::vector<Msg> msgs_;
    std::vector<int> msg_of_q_;
    int gd_trades_ = 0;
    int ne_ = 0;       // events so far
    std::string out_, tail_;
    size_t mark_ = 0;
    std::vector<std::string>* lines_ = nullptr;
};

}  // namespace v15
