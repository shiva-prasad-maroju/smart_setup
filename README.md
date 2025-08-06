smart_setup – One-Click Python Project Setup Tool
Set up any GitHub Python project in seconds: auto-detect dependencies, create virtual/conda environments, fix missing imports, and get a clean summary—all with one command.

🚀 Features
✅ Automatically scans for:

requirements.txt, environment.yml, pyproject.toml, or pure .py files

Undeclared but imported packages

Python version, OS, CUDA, and Git status

✅ Creates:

venv or conda environment (intelligently detected)

Rich visual setup summary using the rich library

✅ Installs:

All required packages

Any missing packages (optional confirmation)

Optionally generates requirements.txt if none exist (using pipreqs)

Sample Output:
✅ Python 3.10 detected
✅ CUDA detected
✅ Conda found
✅ Git repo clean
✅ Detected missing import: xgboost
Proceed with setup? [Y/n]
📁 Project Structure
smart_setup/
├── smart_setup/
│   └── smart_setup.py
│   └── __init__.py
├── setup.py
├── LICENSE
├── README.md
└── requirements.txt
⚙️ Installation (for contributors)
git clone https://github.com/shiva-prasad-maroju/smart_setup.git
cd smart_setup
pip install .
Then use:
smart-setup .
📌 Requirements
Python ≥ 3.7

[Optional] Conda for Conda environment detection

pipreqs, typer, rich, pyyaml, toml, requirements-parser

👨‍💻 Tech Stack
Python 3

Typer (CLI)

Rich (UI)

Pipreqs

AST (for import parsing)

Git + subprocess

📜 License
This project is licensed under the MIT License.

🙋‍♂️ Author
Built by Shiva Prasad
💡 Contributions, stars ⭐, and issues welcome!