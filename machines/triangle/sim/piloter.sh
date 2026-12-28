#!/bin/bash
# Conduire le robot triangle au clavier. La touche se TIENT : relâchée, il s'arrête.
#   i , : avant, arrière     j l : tourner     J L : de côté (majuscules)     q z : plus vite, moins vite
exec docker exec -it triangle-sim bash -c 'source /opt/ros/jazzy/setup.bash &&
    exec ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/triangle/cmd_vel -p speed:=0.4 -p turn:=0.6'
