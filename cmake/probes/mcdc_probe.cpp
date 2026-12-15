// Compiled and linked by condor_setup() to verify MC/DC support.
static bool decide(bool a, bool b, bool c)
{
    return a && (b || c);
}

int main()
{
    return decide(true, false, true) ? 0 : 1;
}
