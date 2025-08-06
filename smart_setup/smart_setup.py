import ast
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Set, Optional
import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress
import requirements
import yaml
import toml
import logging

app = typer.Typer()
console = Console()

def log(msg: str):
    """Log message to console and file."""
    console.print(msg)
    logging.info(msg)

def find_setup_files(directory: str) -> dict:
    """Find setup files and Python files in the project directory."""
    setup_files = {"requirements": [], "conda": [], "pyproject": [], "python": []}
    try:
        directory = str(Path(directory).resolve())
        log(f"Scanning directory: {directory}")
        for root, _, files in os.walk(directory):
            for file in files:
                path = Path(root) / file
                if file == "requirements.txt":
                    setup_files["requirements"].append(path)
                elif file == "environment.yml":
                    setup_files["conda"].append(path)
                elif file == "pyproject.toml":
                    setup_files["pyproject"].append(path)
                elif file.endswith(".py"):
                    setup_files["python"].append(path)
        log(f"Found files: {setup_files}")
        return setup_files
    except Exception as e:
        console.print(f"Error traversing directory: {e}", style="bold red")
        log(f"Error traversing directory: {e}")
        return setup_files

def parse_requirements(file_path: Path) -> List[str]:
    """Parse dependencies from requirements.txt."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                console.print(f"Warning: {file_path} is empty", style="bold yellow")
                log(f"Warning: {file_path} is empty")
                return []
            reqs = requirements.parse(content)
        deps = [req.name.lower() for req in reqs if req.name]
        log(f"Parsed requirements from {file_path}: {deps}")
        return deps
    except Exception as e:
        console.print(f"Error parsing {file_path}: {e}", style="bold red")
        log(f"Error parsing {file_path}: {e}")
        return []

def merge_requirements(requirement_files: List[Path]) -> List[str]:
    """Merge dependencies from multiple requirements.txt files, removing duplicates."""
    all_deps = set()
    for req_file in requirement_files:
        deps = parse_requirements(req_file)
        all_deps.update(deps)
    merged = list(all_deps)
    log(f"Merged requirements: {merged}")
    return merged

def parse_conda_yaml(file_path: Path) -> List[str]:
    """Parse dependencies from environment.yml."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        dependencies = data.get("dependencies", [])
        pip_deps = []
        conda_deps = []
        for dep in dependencies:
            if isinstance(dep, dict) and "pip" in dep:
                pip_deps.extend([dep.lower() for dep in dep["pip"]])
            elif isinstance(dep, str):
                conda_deps.append(dep.split("=")[0].split(">")[0].split("<")[0].strip().lower())
        log(f"Parsed conda file {file_path}: conda_deps={conda_deps}, pip_deps={pip_deps}")
        return conda_deps, pip_deps
    except Exception as e:
        console.print(f"Error parsing {file_path}: {e}", style="bold red")
        log(f"Error parsing {file_path}: {e}")
        return [], []

def parse_pyproject_toml(file_path: Path) -> List[str]:
    """Parse dependencies from pyproject.toml (Poetry/Hatch)."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = toml.load(f)
        poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
        hatch_deps = data.get("project", {}).get("dependencies", [])
        deps = []
        if poetry_deps:
            deps.extend([dep.lower() for dep in poetry_deps.keys() if dep != "python"])
        if hatch_deps:
            deps.extend([dep.split("=")[0].split(">")[0].split("<")[0].strip().lower() for dep in hatch_deps])
        log(f"Parsed pyproject.toml {file_path}: {deps}")
        return deps
    except Exception as e:
        console.print(f"Error parsing {file_path}: {e}", style="bold red")
        log(f"Error parsing {file_path}: {e}")
        return []

def extract_imports(file_path: Path) -> Set[str]:
    """Extract import statements from a Python file."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            tree = ast.parse(f.read(), filename=str(file_path))
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for name in node.names:
                    imports.add(name.name.split(".")[0].lower())
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module.split(".")[0].lower())
        log(f"Extracted imports from {file_path}: {imports}")
        return imports
    except Exception as e:
        console.print(f"Error parsing {file_path}: {e}", style="bold red")
        log(f"Error parsing {file_path}: {e}")
        return set()

def find_missing_imports(python_files: List[Path], declared_deps: List[str]) -> Set[str]:
    """Compare imported modules to declared dependencies."""
    all_imports = set()
    for file in python_files:
        all_imports.update(extract_imports(file))
    declared_set = set(dep.lower() for dep in declared_deps)
    std_libs = {
        "os", "sys", "math", "time", "re", "json", "logging", "subprocess",
        "typing", "pathlib", "datetime", "itertools", "collections", "functools"
    }
    missing = {imp for imp in all_imports if imp not in declared_set and imp not in std_libs}
    log(f"Missing imports: {missing}")
    return missing

def check_python_version(required_version: tuple = (3, 8)) -> bool:
    """Check if the Python version meets requirements."""
    current = sys.version_info[:2]
    if current < required_version:
        console.print(f"Python {required_version[0]}.{required_version[1]} required, found {current[0]}.{current[1]}", style="bold red")
        log(f"Python version check failed: {current} < {required_version}")
        return False
    console.print(f"Python {current[0]}.{current[1]} detected", style="bold green")
    log(f"Python version: {current}")
    return True

def check_cuda() -> bool:
    """Check if CUDA is available."""
    try:
        result = subprocess.run(["nvidia-smi"], capture_output=True, text=True, check=True, timeout=10)
        if "CUDA Version" in result.stdout:
            console.print("CUDA detected", style="bold green")
            log("CUDA detected")
            return True
        console.print("CUDA not detected", style="bold yellow")
        log("CUDA not detected")
        return False
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        console.print("CUDA not detected or nvidia-smi not found", style="bold yellow")
        log("CUDA not detected or nvidia-smi not found")
        return False

def check_os() -> str:
    """Detect operating system."""
    os_name = sys.platform
    console.print(f"Operating System: {os_name}", style="bold blue")
    log(f"Operating System: {os_name}")
    return os_name

def check_system_tools() -> bool:
    """Check if required system tools (pipreqs, conda) are installed."""
    try:
        subprocess.run(["pipreqs", "--version"], capture_output=True, check=True, timeout=5)
        console.print("pipreqs detected", style="bold green")
        log("pipreqs detected")
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        console.print("pipreqs not found. Installing...", style="bold yellow")
        log("Installing pipreqs")
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "pipreqs"], check=True, timeout=60)
            console.print("pipreqs installed successfully", style="bold green")
            log("pipreqs installed successfully")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            console.print("Failed to install pipreqs", style="bold red")
            log("Failed to install pipreqs")
            return False
    try:
        subprocess.run(["conda", "--version"], capture_output=True, check=True, timeout=5)
        console.print("Conda detected", style="bold green")
        log("Conda detected")
        return True
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        console.print("Conda not detected. Conda features will be skipped unless installed.", style="bold yellow")
        log("Conda not detected")
        return False

def create_venv(directory: str, venv_name: str = ".venv", use_conda: bool = False) -> Path:
    """Create and return the path to a virtual environment (venv or Conda)."""
    try:
        venv_path = Path(directory) / venv_name
        if use_conda:
            if not venv_path.exists():
                console.print(f"Creating Conda environment at {venv_name}", style="bold blue")
                log(f"Creating Conda environment at {venv_path}")
                subprocess.run(["conda", "create", "--prefix", str(venv_path), "python=3.8", "-y"], check=True, timeout=300)
            else:
                console.print(f"Conda environment already exists at {venv_path}", style="bold yellow")
                log(f"Conda environment already exists at {venv_path}")
        else:
            if not venv_path.exists():
                console.print(f"Creating virtual environment at {venv_path}", style="bold blue")
                log(f"Creating virtual environment at {venv_path}")
                subprocess.run([sys.executable, "-m", "venv", str(venv_path)], check=True, timeout=60)
            else:
                console.print(f"Virtual environment already exists at {venv_path}", style="bold yellow")
                log(f"Virtual environment already exists at {venv_path}")
        return venv_path
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        console.print(f"Failed to create environment: {e}", style="bold red")
        log(f"Failed to create environment: {e}")
        sys.exit(1)

def activate_venv(venv_path: Path, use_conda: bool = False) -> str:
    """Return the pip path for the virtual environment."""
    if use_conda:
        return "conda"
    if os.name == "posix":
        return str(venv_path / "bin" / "pip")
    return str(venv_path / "Scripts" / "pip.exe")

def install_requirements(deps: List[str], pip_path: str, source: str = "requirements.txt"):
    """Install dependencies using pip with progress feedback."""
    try:
        if not deps:
            console.print(f"No dependencies to install from {source}", style="bold yellow")
            log(f"No dependencies to install from {source}")
            return
        with Progress() as progress:
            task = progress.add_task(f"Installing dependencies from {source}", total=len(deps))
            console.print(f"Installing dependencies from {source}: {deps}", style="bold blue")
            log(f"Installing dependencies from {source}: {deps}")
            temp_req = Path("temp_requirements.txt")
            with open(temp_req, "w", encoding="utf-8") as f:
                f.write("\n".join(deps))
            subprocess.run([pip_path, "install", "-r", str(temp_req)], check=True, timeout=600)
            temp_req.unlink()
            progress.update(task, advance=len(deps))
        console.print(f"Dependencies from {source} installed successfully", style="bold green")
        log(f"Dependencies from {source} installed successfully")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        console.print(f"Failed to install dependencies from {source}: {e}", style="bold red")
        log(f"Failed to install dependencies from {source}: {e}")

def install_conda_deps(conda_deps: List[str], pip_deps: List[str], venv_path: Path):
    """Install dependencies from environment.yml using Conda."""
    try:
        if conda_deps:
            console.print(f"Installing Conda dependencies: {conda_deps}", style="bold blue")
            log(f"Installing Conda dependencies: {conda_deps}")
            subprocess.run(["conda", "install", "--prefix", str(venv_path)] + conda_deps + ["-y"], check=True, timeout=600)
        if pip_deps:
            with Progress() as progress:
                task = progress.add_task("Installing pip dependencies in Conda env", total=len(pip_deps))
                console.print(f"Installing pip dependencies in Conda env: {pip_deps}", style="bold blue")
                log(f"Installing pip dependencies in Conda env: {pip_deps}")
                temp_req = Path("temp_pip_requirements.txt")
                with open(temp_req, "w", encoding="utf-8") as f:
                    f.write("\n".join(pip_deps))
                subprocess.run(["conda", "run", "--prefix", str(venv_path), "pip", "install", "-r", str(temp_req)], check=True, timeout=600)
                temp_req.unlink()
                progress.update(task, advance=len(pip_deps))
        console.print("Conda dependencies installed successfully", style="bold green")
        log("Conda dependencies installed successfully")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        console.print(f"Failed to install Conda dependencies: {e}", style="bold red")
        log(f"Failed to install Conda dependencies: {e}")

def generate_requirements(directory: str, pip_path: str) -> List[str]:
    """Generate and install requirements using pipreqs."""
    try:
        temp_file = Path(directory) / "temp_requirements.txt"
        console.print("Generating requirements from source files...", style="bold blue")
        log("Generating requirements from source files")
        subprocess.run(["pipreqs", directory, "--savepath", str(temp_file), "--force"], check=True, timeout=300)
        deps = parse_requirements(temp_file)
        if deps:
            install_requirements(deps, pip_path, source="generated requirements")
        temp_file.unlink(missing_ok=True)
        return deps
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        console.print(f"Failed to generate/install requirements: {e}", style="bold red")
        log(f"Failed to generate/install requirements: {e}")
        return []

def check_git_status(directory: str):
    """Check if the Git repository is clean."""
    git_path = Path(directory) / ".git"
    if git_path.exists():
        try:
            result = subprocess.run(["git", "status", "--porcelain"], cwd=directory, check=True, capture_output=True, text=True, timeout=10)
            if result.stdout.strip():
                console.print("⚠️ Git repo has uncommitted changes", style="bold yellow")
                log("Git repo has uncommitted changes")
            else:
                console.print("✅ Git repository clean", style="bold green")
                log("Git repository clean")
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            console.print("⚠️ Git repo dirty or error occurred", style="bold yellow")
            log("Git repo dirty or error occurred")
    else:
        console.print("⚠️ Not a Git repository", style="bold yellow")
        log("Not a Git repository")

def get_permission(setup_summary: str) -> bool:
    """Prompt user for permission to proceed with setup."""
    console.print("\nSetup Summary:", style="bold magenta")
    console.print(setup_summary)
    log(f"Setup summary: {setup_summary}")
    try:
        return typer.confirm("Proceed with installation?", default=True)
    except typer.Abort:
        console.print("Setup aborted by user", style="bold yellow")
        log("Setup aborted by user")
        return False

@app.command()
def setup(directory: str = ".", requirements_file: Optional[str] = None, use_conda: bool = False):
    """Set up a GitHub project with minimal user intervention."""
    # Initialize logging
    log_file = Path(directory).resolve() / "smart_setup.log"
    logging.basicConfig(filename=log_file, level=logging.INFO, format="%(asctime)s - %(message)s", filemode="a")
    
    console.print(f"Scanning project in {directory}...", style="bold green")
    log(f"Starting setup for directory: {directory}")
    check_git_status(directory)

    # Resolve directory path
    directory = str(Path(directory).resolve())

    # System compatibility checks
    if not check_python_version():
        sys.exit(1)
    check_cuda()
    check_os()
    has_conda = check_system_tools()

    # Find setup files
    setup_files = find_setup_files(directory)
    if not (setup_files["requirements"] or setup_files["conda"] or setup_files["pyproject"] or setup_files["python"]):
        console.print("No setup files or Python files found", style="bold red")
        log("No setup files or Python files found")
        sys.exit(1)
    console.print(f"Found files: {setup_files}", style="bold blue")

    # Determine environment type and dependencies
    use_conda = use_conda or (has_conda and setup_files["conda"] and not setup_files["requirements"] and not setup_files["pyproject"])
    deps_summary = []
    selected_source = None
    selected_deps = []
    if use_conda and setup_files["conda"]:
        deps_summary.append("Using Conda environment with:")
        for conda_file in setup_files["conda"]:
            conda_deps, pip_deps = parse_conda_yaml(conda_file)
            deps_summary.append(f"- {conda_file}: Conda deps={conda_deps}, pip deps={pip_deps}")
            selected_source = conda_file
            selected_deps = conda_deps + pip_deps
    elif setup_files["requirements"] and requirements_file:
        req_path = Path(requirements_file).resolve()
        if req_path in setup_files["requirements"]:
            selected_deps = parse_requirements(req_path)
            deps_summary.append(f"Using specified requirements.txt: {req_path} with {selected_deps}")
            selected_source = req_path
            if not selected_deps:
                console.print(f"No valid dependencies in {req_path}, checking other files...", style="bold yellow")
                log(f"No valid dependencies in {req_path}")
        else:
            console.print(f"Specified file {requirements_file} not found", style="bold red")
            log(f"Specified file {requirements_file} not found")
            sys.exit(1)
    elif setup_files["requirements"]:
        root_req = [f for f in setup_files["requirements"] if f.parent == Path(directory)]
        if root_req:
            selected_deps = parse_requirements(root_req[0])
            if selected_deps:
                deps_summary.append(f"Using root requirements.txt: {root_req[0]} with {selected_deps}")
                selected_source = root_req[0]
            else:
                console.print(f"No valid dependencies in {root_req[0]}, checking other files...", style="bold yellow")
                log(f"No valid dependencies in {root_req[0]}")
        if not selected_source:
            selected_deps = merge_requirements(setup_files["requirements"])
            if selected_deps:
                deps_summary.append(f"Merging {len(setup_files['requirements'])} requirements.txt files: {selected_deps}")
                selected_source = "merged requirements.txt files"
            else:
                console.print("No valid dependencies in requirements.txt files, checking other files...", style="bold yellow")
                log("No valid dependencies in requirements.txt files")
    if not selected_source and setup_files["pyproject"]:
        for toml_file in setup_files["pyproject"]:
            selected_deps = parse_pyproject_toml(toml_file)
            if selected_deps:
                deps_summary.append(f"Using pyproject.toml: {toml_file} with {selected_deps}")
                selected_source = toml_file
                break
    if not selected_source:
        deps_summary.append("No valid dependency files found, will generate requirements from source files.")
        selected_source = "generated requirements"

    # Check for missing imports
    missing_deps = []
    if setup_files["python"]:
        missing_deps = list(find_missing_imports(setup_files["python"], selected_deps))
        if missing_deps:
            deps_summary.append(f"Missing imports detected: {missing_deps}")

    # Prepare setup summary
    env_type = "Conda" if use_conda else "venv"
    setup_summary = f"Environment: {env_type}\nDependencies:\n" + "\n".join(deps_summary)
    if not get_permission(setup_summary):
        sys.exit(0)

    # Create virtual environment
    venv_path = create_venv(directory, use_conda=use_conda)
    pip_path = activate_venv(venv_path, use_conda=use_conda)

    # Install dependencies
    if use_conda and setup_files["conda"]:
        for conda_file in setup_files["conda"]:
            conda_deps, pip_deps = parse_conda_yaml(conda_file)
            install_conda_deps(conda_deps, pip_deps, venv_path)
    elif setup_files["requirements"] and requirements_file:
        req_path = Path(requirements_file).resolve()
        deps = parse_requirements(req_path)
        if deps:
            install_requirements(deps, pip_path, source=str(req_path))
        else:
            console.print(f"Skipping installation from {req_path} due to no valid dependencies", style="bold yellow")
            log(f"Skipping installation from {req_path} due to no valid dependencies")
    elif setup_files["requirements"] and selected_source in setup_files["requirements"]:
        deps = parse_requirements(selected_source)
        if deps:
            install_requirements(deps, pip_path, source=str(selected_source))
        else:
            console.print(f"Skipping installation from {selected_source} due to no valid dependencies", style="bold yellow")
            log(f"Skipping installation from {selected_source} due to no valid dependencies")
    elif setup_files["requirements"] and selected_source == "merged requirements.txt files":
        deps = merge_requirements(setup_files["requirements"])
        if deps:
            install_requirements(deps, pip_path, source=selected_source)
        else:
            console.print("Skipping installation from merged requirements.txt files due to no valid dependencies", style="bold yellow")
            log("Skipping installation from merged requirements.txt files due to no valid dependencies")
    elif setup_files["pyproject"] and selected_source in setup_files["pyproject"]:
        deps = parse_pyproject_toml(selected_source)
        if deps:
            install_requirements(deps, pip_path, source=str(selected_source))
        else:
            console.print(f"Skipping installation from {selected_source} due to no valid dependencies", style="bold yellow")
            log(f"Skipping installation from {selected_source} due to no valid dependencies")
    else:
        selected_deps = generate_requirements(directory, pip_path)

    # Install missing dependencies
    if missing_deps and typer.confirm(f"Install missing dependencies? {missing_deps}", default=False):
        install_requirements(missing_deps, pip_path, source="missing imports")
        selected_deps.extend(missing_deps)
        deps_summary.append(f"Installed missing imports: {missing_deps}")

    # Rich Summary Table
    table = Table(title="🛠 Setup Summary", show_lines=True)
    table.add_column("Component", style="cyan bold")
    table.add_column("Status", style="green")
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"
    table.add_row("Python Version", f"✅ {py_ver}")
    table.add_row("CUDA", "✅ Detected" if check_cuda() else "❌ Not Detected")
    table.add_row("Conda", "✅ Found" if has_conda else "❌ Not Found")
    table.add_row("Git Status", "✅ Clean" if not subprocess.run(["git", "status", "--porcelain"], cwd=directory, capture_output=True, text=True, timeout=10).stdout.strip() else "⚠️ Dirty")
    table.add_row("Environment", f"✅ {'Conda' if use_conda else 'venv'}")
    table.add_row("Dependencies", f"✅ {', '.join(selected_deps) if selected_deps else 'None'}")
    console.print(table)

    # Final instructions
    if use_conda:
        console.print(f"\nSetup complete! Activate the environment with:\nconda activate {venv_path}", style="bold green")
        log(f"Setup complete! Activate with: conda activate {venv_path}")
    else:
        activate_cmd = "source .venv/bin/activate" if os.name == "posix" else ".venv\\Scripts\\activate"
        console.print(f"\nSetup complete! Activate the environment with:\n{activate_cmd}", style="bold green")
        log(f"Setup complete! Activate with: {activate_cmd}")

if __name__ == "__main__":
    app()