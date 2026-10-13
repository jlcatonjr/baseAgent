// cda_v15_batch.cpp -- the batch program of conformance/PROTOCOL.md for the C++ port of the v15 market.
//
//   cda_v15_batch                                  # the protocol: stdin -> "<canonical> <recorded> <n_events>" lines
//   cda_v15_batch --stream world arm Q seed grid   # debugging: the canonical event stream, one event per line
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "cda_v15.hpp"

using namespace v15;

static bool parse_int(const std::string& s, int64_t& out) {
    if (s.empty()) return false;
    char* end = nullptr;
    long long v = std::strtoll(s.c_str(), &end, 10);
    if (*end != '\0') return false;
    out = v;
    return true;
}

static Run make_run(const std::string& world, const std::string& arm, const std::string& q, const std::string& seed,
                    const std::string& grid) {
    const World* w = find_world(world);
    if (!w) throw std::runtime_error("unknown world " + world);
    Arm a;
    if (!find_arm(arm, a)) throw std::runtime_error("unknown or non-control arm " + arm);
    int64_t Q = Run::NONE, sd = 0, g = 0;
    if (q != "none") {
        if (!parse_int(q, Q) || Q < 0) throw std::runtime_error("bad Q " + q);
    }
    if (!parse_int(seed, sd)) throw std::runtime_error("bad seed " + seed);
    if (!parse_int(grid, g) || g <= 0) throw std::runtime_error("bad grid_step " + grid);
    return Run(*w, a, int(Q), sd, int(g));
}

int main(int argc, char** argv) {
    try {
        if (argc == 7 && std::string(argv[1]) == "--stream") {
            Run r = make_run(argv[2], argv[3], argv[4], argv[5], argv[6]);
            std::vector<std::string> lines;
            r.run("null", &lines);
            for (const std::string& l : lines) std::printf("%s\n", l.c_str());
            return 0;
        }
        if (argc != 1) {
            std::fprintf(stderr, "usage: cda_v15_batch  |  cda_v15_batch --stream world arm Q seed grid_step\n");
            return 2;
        }
        std::string code;
        if (!std::getline(std::cin, code)) throw std::runtime_error("missing the recorded code identity line");
        if (!code.empty() && code.back() == '\r') code.pop_back();
        std::string line;
        while (std::getline(std::cin, line)) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (line.find_first_not_of(" \t") == std::string::npos) continue;
            std::istringstream is(line);
            std::string world, arm, q, seed, grid, extra;
            if (!(is >> world >> arm >> q >> seed >> grid) || (is >> extra))
                throw std::runtime_error("bad run line: " + line);
            Run r = make_run(world, arm, q, seed, grid);
            Result res = r.run(code);
            std::printf("%s %s %d\n", res.canonical_sha.c_str(), res.recorded_sha.c_str(), res.n_events);
            std::fflush(stdout);
        }
        return 0;
    } catch (const std::exception& e) {
        std::printf("ERROR %s\n", e.what());
        std::fflush(stdout);
        return 1;
    }
}
