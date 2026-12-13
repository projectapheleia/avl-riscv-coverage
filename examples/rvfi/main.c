// A short program for RV32IMC : loads and stores of each size, branches, calls, multiplication and division

#include <stdint.h>

#define N 16

static volatile int32_t  words[N];
static volatile int16_t  halves[N];
static volatile uint8_t  bytes[N];

static uint32_t checksum(const volatile int32_t *a, int n)
{
    uint32_t sum = 0;
    for (int i = 0; i < n; i++)
        sum = sum * 31u + (uint32_t)a[i];
    return sum;
}

static void sort(volatile int32_t *a, int n)
{
    for (int i = 1; i < n; i++) {
        int32_t v = a[i];
        int j = i - 1;
        while (j >= 0 && a[j] > v) {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = v;
    }
}

int main(void)
{
    uint32_t x = 0x12345678;
    for (int i = 0; i < N; i++) {
        x = x * 1103515245u + 12345u;
        words[i]  = (int32_t)x >> (i & 7);
        halves[i] = (int16_t)(x >> 8);
        bytes[i]  = (uint8_t)(x >> 16);
    }

    sort(words, N);
    for (int i = 1; i < N; i++)
        if (words[i - 1] > words[i])
            return 1;

    // A narrow load straight after a narrow store to the same bytes, at each offset in a word
    for (int i = 0; i < 4; i++) {
        bytes[i] = (uint8_t)(i + 1);
        if (bytes[i] != i + 1)
            return 1;
    }
    halves[1] = 7;
    if (halves[1] != 7)
        return 1;

    int32_t q = 0, r = 0;
    for (int i = 0; i < N; i++) {
        int32_t d = halves[i] | 1;
        q += words[i] / d;
        r ^= (int32_t)((uint32_t)words[i] % (uint32_t)(bytes[i] | 1));
    }

    return (checksum(words, N) ^ (uint32_t)q ^ (uint32_t)r) == 0 ? 1 : 0;
}
