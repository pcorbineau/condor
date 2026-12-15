#include "fizzbuzz.hpp"

// Full MC/DC on the && decision, but `n % 5 == 0` is never false.
int main() {
    return fizzbuzz(15) == "FizzBuzz" && fizzbuzz(5) == "Buzz" && fizzbuzz(3) == "Fizz" ? 0 : 1;
}
