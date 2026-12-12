// Both harts run main, with their hart number. They share a counter, which they increment
// with an atomic memory operation (amoadd.w).

#define COUNT 100

static int counter;
static volatile int done[2];

int main(long hart) {
    for (int i = 0; i < COUNT; i++)
        __atomic_fetch_add(&counter, 1, __ATOMIC_SEQ_CST);

    done[hart] = 1;

    // Only hart 0 ends the simulation
    if (hart != 0)
        for (;;)
            ;

    while (!done[1])
        ;

    return counter == 2 * COUNT ? 0 : 1;
}
