from setuptools import setup

setup(
    name="tuikit",
    version="1.0.0",
    description="Terminal UI Framework",
    py_modules=["tuikit"],
    python_requires=">=3.10",
    entry_points={
        "console_scripts": [
            "tuikit=tuikit:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: Other/Proprietary License",
        "Operating System :: OS Independent",
    ],
)
