# Le robot triangle, à part : son image, ses paquets, rien de Didier (gravé par tests/architecture).
FROM ros:jazzy-ros-base
RUN apt-get update && apt-get install -y \
    ros-jazzy-ros-gz-bridge \
    ros-jazzy-ros-gz-sim \
    ros-jazzy-xacro \
    ros-jazzy-teleop-twist-keyboard \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /triangle_ws
COPY --from=triangle_drive . src/triangle_drive
COPY --from=triangle_sim . src/triangle_sim
RUN . /opt/ros/jazzy/setup.sh && colcon build
COPY entree.sh epreuve.py ./
ENTRYPOINT ["/bin/bash", "/triangle_ws/entree.sh"]
