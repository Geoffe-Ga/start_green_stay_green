// Catch2 tests for the pure greeting logic (src/greeting.cpp).
// Builds with plain CMake + Conan — no Tizen Studio required.
#include <catch2/catch_test_macros.hpp>
#include <string>

#include "greeting.h"

using wrist_pulse::format_greeting;

TEST_CASE("greeting is assembled from the project name", "[greeting]") {
    // format_greeting() assembles its argument into the message, so this
    // verifies real logic rather than comparing two identical literals.
    const std::string project = "wrist-pulse";
    REQUIRE(format_greeting(project) == "Hello from " + project + "!");
}

TEST_CASE("greeting reflects an arbitrary name", "[greeting]") {
    REQUIRE(format_greeting("tizen") == "Hello from tizen!");
}
