// A small workload for the compiler to turn into a mix of integer, multiply / divide,
// floating point and compressed instructions.

#define N 16

// volatile : the compiler must not work the answers out for itself
static volatile unsigned seed = 12345;

static unsigned next(void) {
    seed = seed * 1103515245u + 12345u;
    return (seed >> 16) & 0x7fff;
}

static void sort(int *v, int n) {
    for (int i = 1; i < n; i++) {
        int key = v[i];
        int j = i - 1;
        while (j >= 0 && v[j] > key) {
            v[j + 1] = v[j];
            j--;
        }
        v[j + 1] = key;
    }
}

static long gcd(long a, long b) {
    while (b != 0) {
        long t = a % b;
        a = b;
        b = t;
    }
    return a;
}

static double mean(const int *v, int n) {
    double sum = 0.0;
    for (int i = 0; i < n; i++)
        sum += v[i];
    return sum / n;
}

int main(void) {
    int v[N];

    for (int i = 0; i < N; i++)
        v[i] = next() - 0x4000;

    sort(v, N);
    for (int i = 1; i < N; i++)
        if (v[i - 1] > v[i])
            return 1;

    if (gcd(1071, 462) != 21)
        return 2;

    double m = mean(v, N);
    if (m < v[0] || m > v[N - 1])
        return 3;

    return 0;
}
