// Loops and conditions : branches forwards and backwards, taken and not taken

static volatile unsigned start = 27;

// Number of steps for n to reach 1
static int collatz(unsigned n) {
    int steps = 0;
    while (n != 1) {
        if (n & 1)
            n = 3 * n + 1;
        else
            n >>= 1;
        steps++;
    }
    return steps;
}

static int primes(int limit) {
    int count = 0;
    for (int n = 2; n < limit; n++) {
        int prime = 1;
        for (int d = 2; d * d <= n; d++) {
            if (n % d == 0) {
                prime = 0;
                break;
            }
        }
        count += prime;
    }
    return count;
}

int main(void) {
    if (collatz(start) != 111)
        return 1;

    if (primes(100) != 25)
        return 2;

    return 0;
}
