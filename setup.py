# THIS FILE HELPS THE pyproject.toml file automatically find packages in the common directory

from setuptools import setup, find_packages

setup(
    name="common",
    version="1.0",
    packages=find_packages(),
    description="Common code for Kitsa projects",
)