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

add_library(marketmind_runtime STATIC
    cpp/src/event_scheduler.cpp
)

target_include_directories(marketmind_runtime PUBLIC
    cpp/include
)

target_link_libraries(marketmind_runtime PUBLIC
    marketmind_exchange
)

set_target_properties(marketmind_runtime PROPERTIES
    POSITION_INDEPENDENT_CODE ON
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(marketmind_runtime PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

if(BUILD_TESTING)
    add_executable(scheduler_tests
        cpp/tests/test_event_scheduler.cpp
    )

    target_link_libraries(scheduler_tests PRIVATE
        marketmind_runtime
    )

    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(scheduler_tests PRIVATE
            -Wall -Wextra -Wpedantic
        )
    endif()

    add_test(NAME scheduler_tests COMMAND scheduler_tests)
endif()

add_library(marketmind_ledger STATIC
    cpp/src/ledger.cpp
)

target_link_libraries(marketmind_ledger PUBLIC
    marketmind_runtime
)

set_target_properties(marketmind_ledger PROPERTIES
    POSITION_INDEPENDENT_CODE ON
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(marketmind_ledger PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

if(BUILD_TESTING)
    add_executable(ledger_tests
        cpp/tests/test_ledger.cpp
    )

    target_link_libraries(ledger_tests PRIVATE
        marketmind_ledger
    )

    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(ledger_tests PRIVATE
            -Wall -Wextra -Wpedantic
        )
    endif()

    add_test(NAME ledger_tests COMMAND ledger_tests)
endif()

add_library(marketmind_reservations STATIC
    cpp/src/reservations.cpp
)

target_link_libraries(marketmind_reservations PUBLIC
    marketmind_ledger
)

set_target_properties(marketmind_reservations PROPERTIES
    POSITION_INDEPENDENT_CODE ON
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(marketmind_reservations PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

if(BUILD_TESTING)
    add_executable(reservation_tests
        cpp/tests/test_reservations.cpp
    )

    target_link_libraries(reservation_tests PRIVATE
        marketmind_reservations
    )

    add_test(
        NAME reservation_tests
        COMMAND reservation_tests
    )
endif()

target_sources(marketmind_exchange PRIVATE
    cpp/src/exchange_snapshot.cpp
)

if(BUILD_TESTING)
    add_executable(exchange_snapshot_tests
        cpp/tests/test_exchange_snapshot.cpp
    )

    target_link_libraries(exchange_snapshot_tests PRIVATE
        marketmind_exchange
    )

    add_test(
        NAME exchange_snapshot_tests
        COMMAND exchange_snapshot_tests
    )
endif()

add_library(marketmind_market STATIC
    cpp/src/market.cpp
)

target_link_libraries(marketmind_market PUBLIC
    marketmind_reservations
)

set_target_properties(marketmind_market PROPERTIES
    POSITION_INDEPENDENT_CODE ON
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(marketmind_market PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

if(BUILD_TESTING)
    add_executable(market_tests
        cpp/tests/test_market.cpp
    )

    target_link_libraries(market_tests PRIVATE
        marketmind_market
    )

    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(market_tests PRIVATE
            -Wall -Wextra -Wpedantic
        )
    endif()

    add_test(NAME market_tests COMMAND market_tests)
endif()

add_library(marketmind_simulation STATIC
    cpp/src/simulation.cpp
)

target_link_libraries(marketmind_simulation PUBLIC
    marketmind_market
)

set_target_properties(marketmind_simulation PROPERTIES
    POSITION_INDEPENDENT_CODE ON
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(marketmind_simulation PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

if(BUILD_TESTING)
    add_executable(simulation_tests
        cpp/tests/test_simulation.cpp
    )

    target_link_libraries(simulation_tests PRIVATE
        marketmind_simulation
    )

    add_test(NAME simulation_tests COMMAND simulation_tests)
endif()

target_sources(marketmind_market PRIVATE
    cpp/src/market_checkpoint.cpp
)

target_sources(marketmind_simulation PRIVATE
    cpp/src/simulation_checkpoint.cpp
)

if(BUILD_TESTING)
    add_executable(checkpoint_tests
        cpp/tests/test_checkpoint.cpp
    )

    target_link_libraries(checkpoint_tests PRIVATE
        marketmind_simulation
    )

    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(checkpoint_tests PRIVATE
            -Wall -Wextra -Wpedantic
        )
    endif()

    add_test(NAME checkpoint_tests COMMAND checkpoint_tests)
endif()

add_executable(market_benchmark
    benchmarks/benchmark_market.cpp
)

target_link_libraries(market_benchmark PRIVATE
    marketmind_simulation
)

if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(market_benchmark PRIVATE
        -Wall -Wextra -Wpedantic
    )
endif()

target_sources(marketmind_exchange PRIVATE
    cpp/src/exchange_transaction.cpp
)

target_sources(marketmind_exchange PRIVATE
    cpp/src/exchange_execution.cpp
)

if(BUILD_TESTING)
    add_executable(market_differential_tests
        cpp/tests/test_market_differential.cpp
    )

    target_link_libraries(market_differential_tests PRIVATE
        marketmind_market
    )

    if(CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
        target_compile_options(market_differential_tests PRIVATE
            -Wall -Wextra -Wpedantic
        )
    endif()

    add_test(
        NAME market_differential_tests
        COMMAND market_differential_tests
    )
endif()

option(
    MARKETMIND_BUILD_PYTHON
    "Build the native Python research interface"
    OFF
)

if(MARKETMIND_BUILD_PYTHON)
    set(PYBIND11_FINDPYTHON ON)

    find_package(
        Python 3.12 REQUIRED
        COMPONENTS Interpreter Development.Module
    )

    find_package(pybind11 CONFIG REQUIRED)

    pybind11_add_module(
        _marketmind MODULE NO_EXTRAS
        cpp/bindings/python_module.cpp
    )

    target_link_libraries(
        _marketmind PRIVATE marketmind_simulation
    )

    set_target_properties(
        _marketmind PROPERTIES
        LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/python"
    )

    if(BUILD_TESTING)
        add_test(
            NAME python_integration_tests
            COMMAND ${CMAKE_COMMAND} -E env
                "PYTHONPATH=$<TARGET_FILE_DIR:_marketmind>:${CMAKE_SOURCE_DIR}"
                ${Python_EXECUTABLE} -m unittest discover
                -s "${CMAKE_SOURCE_DIR}/tests"
                -p "test_*.py" -v
        )
    endif()
endif()
