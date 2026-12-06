cmake_minimum_required(VERSION 3.16)
project(major_host C)

set(CMAKE_C_STANDARD 99)
set(CMAKE_C_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
add_compile_options(-Wall -Wextra -Wno-unused-parameter)

set(ENGINE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../engine)
file(GLOB ENGINE_SRC ${ENGINE_DIR}/src/*.c)

# Engine as shipped (plain malloc): reference dumps and tests.
add_library(needle_engine STATIC ${ENGINE_SRC})
target_include_directories(needle_engine PUBLIC ${ENGINE_DIR}/include)
target_link_libraries(needle_engine PUBLIC m)

add_executable(nd_dump nd_dump.c)
target_link_libraries(nd_dump PRIVATE needle_engine)
add_executable(nd_gtest nd_gtest.c)
target_link_libraries(nd_gtest PRIVATE needle_engine)

# Engine with every allocation routed through the ESP32-S3 budget tracker:
# ND_ALLOC -> PSRAM pool, ND_ALLOC_FAST -> internal SRAM pool.
add_library(needle_engine_budget STATIC ${ENGINE_SRC} nd_budget.c)
target_include_directories(needle_engine_budget PUBLIC ${ENGINE_DIR}/include
                           ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_options(needle_engine_budget PUBLIC
  -include ${CMAKE_CURRENT_SOURCE_DIR}/nd_budget_hooks.h)
target_link_libraries(needle_engine_budget PUBLIC m)

add_executable(nd_chat nd_chat_cli.c nd_hostpar.c)
target_link_libraries(nd_chat PRIVATE needle_engine_budget pthread)

# Serving build: plain malloc, -O3 for this CPU, row-parallel GEMV (--threads N).
add_library(needle_engine_fast STATIC ${ENGINE_SRC})
target_include_directories(needle_engine_fast PUBLIC ${ENGINE_DIR}/include)
target_compile_options(needle_engine_fast PRIVATE -O3 -march=native)
target_link_libraries(needle_engine_fast PUBLIC m)
add_executable(nd_serve nd_chat_cli.c nd_hostpar.c nd_budget.c)
target_compile_options(nd_serve PRIVATE -O3 -march=native)
target_link_libraries(nd_serve PRIVATE needle_engine_fast pthread)
