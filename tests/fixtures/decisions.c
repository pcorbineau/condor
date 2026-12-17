/* Fixture for analysis tests: decisions at known positions. */
int three(int a, int b, int c)
{
    return a && (b || c);
}

int coupled(int x)
{
    return (x > 0) && (x > 0);
}

int cast(int a, int b)
{
    return (int)a && b;
}
