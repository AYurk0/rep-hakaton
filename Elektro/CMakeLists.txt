cmake_minimum_required(VERSION 3.19)
project(Elektro LANGUAGES C CXX)
set(shell "${CMAKE_CURRENT_SOURCE_DIR}/..")
set(42GUI ON CACHE BOOL "Native 42 graphics")
set(cJSON+ ON CACHE BOOL "Flight data")
add_subdirectory("${shell}/42support" shell)

# Only the simulation loop calls our controller and telemetry hooks.
set_property(SOURCE "${shell}/42change/Source/42exec.c" TARGET_DIRECTORY 42sh
    APPEND PROPERTY COMPILE_DEFINITIONS
    shFlightSoftWare=teamControl initExtReport=teamStart ExtReport=teamStep)
set_property(SOURCE "${shell}/42dev/SPSModel.c" TARGET_DIRECTORY 42sh PROPERTY HEADER_FILE_ONLY TRUE)
target_sources(42sh PRIVATE mission.c bridge.c)
set_target_properties(42sh PROPERTIES OUTPUT_NAME Elektro40
    RUNTIME_OUTPUT_DIRECTORY "${shell}/42core")

# The teaching project links 32-bit Windows libraries by default.
if(WIN32 AND 42GUI)
    get_target_property(libs 42sh LINK_LIBRARIES)
    list(FILTER libs EXCLUDE REGEX "(glew|freeglut)/lib/")
    set_property(TARGET 42sh PROPERTY LINK_LIBRARIES "${libs}")
    target_sources(42sh PRIVATE "${shell}/42support/glew/src/glew.c")
    target_compile_definitions(42sh PRIVATE GLEW_STATIC)
    if(CMAKE_SIZEOF_VOID_P EQUAL 8)
        set(arch "x64/")
    endif()
    set(glut "${shell}/42support/freeglut")
    target_link_libraries(42sh PRIVATE "${glut}/lib/${arch}libfreeglut.a")
    configure_file("${glut}/bin/${arch}freeglut.dll" "${shell}/42core/freeglut.dll" COPYONLY)
endif()

target_compile_definitions(42sh PRIVATE ELEKTRO_REPORT)
