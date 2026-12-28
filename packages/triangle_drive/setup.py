from setuptools import find_packages, setup

package_name = 'triangle_drive'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='dadou',
    maintainer_email='achats@duvam.net',
    description='Conduite du robot triangle : cmd_vel vers trois roues motrices orientables',
    license='MIT',
    tests_require=['pytest'],
    entry_points={'console_scripts': ['conduite = triangle_drive.conduite_node:main']},
)
