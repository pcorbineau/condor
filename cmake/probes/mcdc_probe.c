/* Compiled and linked by condor_setup() to verify MC/DC support. */
static int decide(int a, int b, int c)
{
    return (a && (b || c)) ? 1 : 0;
}

int main(void)
{
    return decide(1, 0, 1) - 1;
}
