# The portable engine (../../../../engine) as an ESP-IDF component.
set(ENGINE ${CMAKE_CURRENT_LIST_DIR}/../../../../engine)
file(GLOB ENGINE_SRC ${ENGINE}/src/*.c)
idf_component_register(SRCS ${ENGINE_SRC}
                       INCLUDE_DIRS ${ENGINE}/include
                       REQUIRES heap esp_timer esp_common)
target_compile_options(${COMPONENT_LIB} PRIVATE -O2 -Wno-unused-parameter)
# Uncomment for per-phase timings at boot:
# target_compile_definitions(${COMPONENT_LIB} PRIVATE ND_PROFILE)
