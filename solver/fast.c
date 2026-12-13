#include "parse.h"
#include "decode.h"
#include "sim.h"
#include <stdlib.h>
#include <string.h>

// Use the verifier's reset/repeat expansion. Arms with B stop independently.
static const char external[] = ".GgRrPpAaEe";
static const char internal[] = " frdaeqgtws";
static char translate(char x, const char *from, const char *to) {
    if (!x) return to[0];
    const char *p = strchr(from, x);
    return p ? to[p-from] : to[0];
}
struct context {
    struct puzzle_file *pf;
    struct solution_file *sf;
};

void release_case(struct context *ctx) {
    free_puzzle_file(ctx->pf);
    free_solution_file(ctx->sf);
    free(ctx);
}
struct context *open_case(unsigned char *p, int pn, unsigned char *s, int sn,
                          int n, int length, char *out) {
    struct context *ctx = calloc(1, sizeof(*ctx));
    ctx->pf = parse_puzzle_byte_string((struct byte_string){p,pn});
    ctx->sf = parse_solution_byte_string((struct byte_string){s,sn});
    struct solution sol = {0};
    const char *error = NULL;
    if (!ctx->pf || !ctx->sf || !decode_solution(&sol,ctx->pf,ctx->sf,&error) ||
        sol.number_of_arms != n || sol.production || sol.number_of_conduits) {
        destroy(&sol, NULL);
        release_case(ctx);
        return NULL;
    }
    for (int j=0; j<n; j++) {
        for (int t=0; t<length; t++) {
            int64_t k = t-sol.arm_tape_start_cycle[j];
            if (k>=0 && sol.arm_tape_halt_index[j]==SIZE_MAX && sol.tape_period)
                k %= sol.tape_period;
            char inst = (k>=0 && k<sol.arm_tape_length[j] && k<sol.arm_tape_halt_index[j]) ?
                sol.arm_tape[j][k] : ' ';
            *out++ = translate(inst,internal,external);
        }
    }
    destroy(&sol,NULL);
    return ctx;
}

int evaluate(struct context *ctx, const char *rows, int length, int limit, int *values) {
    struct solution s = {0};
    struct board b = {0};
    const char *error = NULL;
    if (!decode_solution(&s,ctx->pf,ctx->sf,&error)) {
        destroy(&s,NULL);
        return -1;
    }
    for (size_t j=0; j<s.number_of_arms; j++) {
        free(s.arm_tape[j]);
        s.arm_tape[j]=malloc(length+1);
        for (int t=0;t<length;t++)
            s.arm_tape[j][t]=translate(*rows++,external,internal);
        s.arm_tape_start_cycle[j]=0;
        s.arm_tape_length[j]=s.arm_tape_halt_index[j]=length;
    }
    s.tape_period=0;
    initial_setup(&s,&b,0);
    while (!b.complete && !b.collision && b.cycle<limit) run(&s,&b);
    int ok=b.complete && !b.collision && !b.overlap;
    values[0]=(int)b.cycle;
    values[1]=(int)used_area(&b);
    destroy(&s,&b);
    return ok;
}
