import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'telecommande_core'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    # Les polices Ubuntu Sans embarquées : le rendu est le même partout.
    package_data={'telecommande_core': ['polices/*']},
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='dadou',
    maintainer_email='achats@duvam.net',
    description='La télécommande du spectacle : fil, ordres, STOP et GO, écran Régie dessiné avec Pillow',
    license='MIT',
    tests_require=['pytest'],
    entry_points={'console_scripts': ['telecommande_node = telecommande_core.noeud:main']},
)
