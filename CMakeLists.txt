cmake_minimum_required(VERSION 3.20)

project(
    MarketMind
    VERSION 0.1.0
    LANGUAGES CXX
)

set(CMAKE_CXX_EXTENSIONS OFF)

include(CTest)

add_library(marketmind_exchange STATIC
    cpp/vendor/hft/src/order_book.cpp
)

target_include_directories(marketmind_exchange PUBLIC
    cpp/vendor/hft/include
)

target_compile_features(marketmind_exchange PUBLIC
    cxx_std_20
)

set_target_properties(marketmind_exchange PROPERTIES
    POSITION_INDEPENDENT_CODE ON
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(marketmind_exchange PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

if(BUILD_TESTING)
    add_executable(exchange_regression_tests
        cpp/vendor/hft/tests/test_order_book.cpp
    )

    target_link_libraries(exchange_regression_tests PRIVATE
        marketmind_exchange
    )

    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(exchange_regression_tests PRIVATE
            -Wall -Wextra -Wpedantic
        )
    endif()

    add_test(
        NAME exchange_regression_tests
        COMMAND exchange_regression_tests
    )
endif()
