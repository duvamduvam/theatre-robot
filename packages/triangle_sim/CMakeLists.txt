cmake_minimum_required(VERSION 3.8)
project(triangle_sim)

find_package(ament_cmake REQUIRED)
install(DIRECTORY launch config modele DESTINATION share/${PROJECT_NAME})
ament_package()
