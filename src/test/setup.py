from setuptools import find_packages, setup

package_name = 'd435_acceptance_test'

setup(
    name=package_name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='spark',
    maintainer_email='spark@localhost',
    description='D435 三维视觉深度摄像头验收测试',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'd435_acceptance_test = d435_acceptance_test.d435_acceptance_test:main',
        ],
    },
)
