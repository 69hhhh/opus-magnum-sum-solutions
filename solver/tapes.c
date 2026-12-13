#include "parse.h"
#include "decode.h"
#include "sim.h"

static char action(char inst)
{
    switch (inst) {
        case 'f': return 'G'; case 'r': return 'g';
        case 'd': return 'R'; case 'a': return 'r';
        case 'w': return 'E'; case 's': return 'e';
        case 'e': return 'P'; case 'q': return 'p';
        case 'g': return 'A'; case 't': return 'a';
        case ' ': case 0: return '.';
        default: return '?';
    }
}

// Read the same arm order as the source file and let omsim expand C and X.
int expand_tapes(unsigned char *p, int pn, unsigned char *s, int sn,
                 int count, int stride, char *out, int *starts)
{
    struct puzzle_file *pf = parse_puzzle_byte_string((struct byte_string){p,pn});
    struct solution_file *sf = parse_solution_byte_string((struct byte_string){s,sn});
    struct solution sol = {0};
    struct board b = {0};
    const char *error = NULL;
    int result = -1;
    if (!pf || !sf || !decode_solution(&sol,pf,sf,&error) || sol.number_of_arms != count
            || !sol.tape_period || sol.tape_period > stride)
        goto done;
    for (int i = 0; i < count; ++i) {
        if (sol.arm_tape_length[i] && sol.arm_tape_halt_index[i] != SIZE_MAX)
            goto done;
        starts[i] = sol.arm_tape_start_cycle[i];
        for (int j = 0; j < sol.tape_period; ++j) {
            char c = j < sol.arm_tape_length[i] ? action(sol.arm_tape[i][j]) : '.';
            if (c == '?') goto done;
            out[i*stride+j] = c;
        }
    }
    result = (int)sol.tape_period;
done:
    destroy(&sol,&b);
    free_solution_file(sf);
    free_puzzle_file(pf);
    return result;
}
