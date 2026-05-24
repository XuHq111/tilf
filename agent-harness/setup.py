from setuptools import setup, find_namespace_packages

setup(
    name="cli-anything-tilf",
    version="1.0.0",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    install_requires=[
        "click>=8.0.0",
        "prompt-toolkit>=3.0.0",
        "PySide6>=6.0.0",
    ],
    entry_points={
        "console_scripts": [
            "cli-anything-tilf=cli_anything.tilf.tilf_cli:main",
        ],
    },
    package_data={
        "cli_anything.tilf": ["skills/*.md"],
    },
    python_requires=">=3.10",
)
