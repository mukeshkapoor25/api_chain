"""
Setup script for API Chain Framework
"""

from setuptools import setup, find_packages
import os

# Read the README file
def read_readme():
    with open("README.md", "r", encoding="utf-8") as fh:
        return fh.read()

# Read requirements
def read_requirements():
    with open("requirements.txt", "r", encoding="utf-8") as fh:
        return [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="api-chain-framework",
    version="1.0.0",
    author="API Chain Framework Team",
    author_email="team@apichain.dev",
    description="Intelligent API orchestration using OpenAI for intent-based API resolution",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    url="https://github.com/api-chain-framework/api-chain-framework",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Internet :: WWW/HTTP :: Dynamic Content",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
    ],
    python_requires=">=3.8",
    install_requires=read_requirements(),
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "coverage>=7.0.0",
        ],
        "docs": [
            "sphinx>=5.0.0",
            "sphinx-rtd-theme>=1.0.0",
            "sphinx-autodoc-typehints>=1.19.0",
        ],
        "all": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "coverage>=7.0.0",
            "sphinx>=5.0.0",
            "sphinx-rtd-theme>=1.0.0",
            "sphinx-autodoc-typehints>=1.19.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "api-chain=api_chain_framework.cli:main",
            "api-chain-demo=api_chain_framework.main:main",
        ],
    },
    include_package_data=True,
    package_data={
        "api_chain_framework": [
            "*.md",
            "examples/*.py",
            "examples/*.json",
        ],
    },
    keywords=[
        "api",
        "orchestration",
        "openai",
        "intent",
        "automation",
        "ai",
        "nlp",
        "microservices",
        "integration",
        "workflow"
    ],
    project_urls={
        "Bug Reports": "https://github.com/api-chain-framework/api-chain-framework/issues",
        "Source": "https://github.com/api-chain-framework/api-chain-framework",
        "Documentation": "https://api-chain-framework.readthedocs.io/",
    },
)