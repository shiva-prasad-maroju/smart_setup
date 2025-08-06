from setuptools import setup, find_packages

setup(
    name="smart_setup",
    version="0.1.0",
    author="Shiva Prasad",
    author_email="your-email@example.com",  # optional
    description="CLI tool to automatically set up Python projects with environment detection and dependency resolution",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    url="https://github.com/shiva-prasad-maroju/smart_setup",  # replace with your GitHub repo
    packages=find_packages(),
    install_requires=[
        "typer[all]",
        "rich",
        "requirements-parser",
        "pyyaml",
        "toml",
        "pipreqs"
    ],
    entry_points={
        "console_scripts": [
            "smart-setup = smart_setup.smart_setup:app"
        ]
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires='>=3.7',
)
