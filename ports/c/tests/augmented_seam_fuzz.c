/* augmented_seam_fuzz.c — drive the native augmented decision seam (core/ba_augmented.h) with whatever the test
 * feeds on stdin, so hostile reply lines can be checked for memory safety and for the fail-closed rule.
 *
 * Built by tests/test_augmented_seam_fuzz.py with -fsanitize=address,undefined (falling back to undefined alone
 * where AddressSanitizer is unavailable). It makes `calls` picks, rotating over the four pick variants that read a
 * reply line (pick, pick_ctx, pick_desc, pick_zi), with n cycling 1..9. Each pick's "ASK ..." line goes to stdout as
 * in a real run; its RESULT goes to stderr as "<n> <rule> <result>", where the test compares it with a Python model
 * of fgets(64) + strtol + the range check. pick_zi's result is reported as an index (price - lo).
 *
 * Usage: augmented_seam_fuzz <calls>   (stdin: the reply stream) */
#include <stdio.h>
#include <stdlib.h>
#include "../core/ba_augmented.h"

int main(int argc, char **argv) {
    int calls = argc > 1 ? atoi(argv[1]) : 0;
    double ctx[9];
    int feats[9 * 3];
    for (int i = 0; i < 9; ++i) {
        ctx[i] = i * 0.125;
        for (int k = 0; k < 3; ++k) feats[i * 3 + k] = i + k;
    }
    ba_augmented_set(1);
    (void)ba_augmented_on;
    (void)ba_augmented_pick_range;
    for (int i = 0; i < calls; ++i) {
        int n = 1 + i % 9, rule = i % n, r;
        switch (i % 4) {
        case 0: r = ba_augmented_pick(n, rule); break;
        case 1: r = ba_augmented_pick_ctx(n, rule, ctx); break;
        case 2: r = ba_augmented_pick_desc(n, rule, "t", feats, 3); break;
        default: r = ba_augmented_pick_zi("buyer", 10, 10 + n - 1, -1, -1, 99, 10 + rule) - 10; break;
        }
        fprintf(stderr, "%d %d %d\n", n, rule, r);
    }
    return 0;
}
